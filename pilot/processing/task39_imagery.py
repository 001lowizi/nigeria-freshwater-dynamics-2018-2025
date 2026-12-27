"""Register and render the dated independent image windows for visual review.

No water masks or classifications are computed. Selection of an optical
display date is based solely on tier, date, radiometric and QA support.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.warp import Resampling, reproject
from scipy.ndimage import gaussian_filter, uniform_filter
from scipy.signal import fftconvolve

from pilot.acquisition import task39_evidence as acq
from pilot.processing import task39_frame as frame

WEB = frame.OUT / "desk"
UTM = "EPSG:32632"
TO_UTM = Transformer.from_crs(6933, 32632, always_xy=True)
TO_WGS = Transformer.from_crs(6933, 4326, always_xy=True)
PAN5 = "CBERS_4_PAN5M_20180321_104_093_L2"
PAN10 = "CBERS_4_PAN10M_20180321_104_093_L2"
LIGHT = "USGS / NASA Landsat, public domain"
CB_CREDIT = "INPE CBERS-4, CC BY 4.0, locally registered display"
JAXA_CREDIT = "© JAXA/EORC, PALSAR-2 v200. Rendered research view only."


def load(scene: str, band: str):
    with rasterio.open(acq.RAW / "windows" / scene / (band + ".tif")) as ds:
        return ds.read(1), ds.transform


def _on_grid(data, origin, target, shape, source_crs=UTM, resampling=Resampling.nearest):
    output = np.zeros(shape, dtype=np.float32)
    reproject(data, output, src_crs=source_crs, src_transform=origin, dst_crs=UTM,
              dst_transform=target, resampling=resampling)
    return output


def _texture(data):
    high = data.astype(np.float32) - gaussian_filter(data.astype(np.float32), 2)
    return np.clip(high / np.percentile(abs(high[100:730, 100:730]), 95), -1, 1)


def _peak(source, search):
    """Normalized cross correlation with a local parabolic subpixel peak."""
    def corr(a, b):
        return fftconvolve(a, b[::-1, ::-1], mode="valid")

    kernel = source.astype(np.float64) - source.mean()
    ones = np.ones_like(kernel)
    variance = corr(search ** 2, ones) - corr(search, ones) ** 2 / source.size
    denom = np.sqrt(np.maximum(variance * np.sum(kernel ** 2), 1e-12))
    scores = corr(search, kernel) / denom
    r, c = np.unravel_index(scores.argmax(), scores.shape)

    def offset(a, b, d):
        return .5 * (a - d) / (a - 2 * b + d) if a - 2 * b + d else 0.

    if not (0 < r < scores.shape[0] - 1 and 0 < c < scores.shape[1] - 1):
        return 0., 0., 0.
    return (c + offset(*scores[r, c-1:c+2]) - (scores.shape[1] - 1) / 2,
            r + offset(*scores[r-1:r+2, c]) - (scores.shape[0] - 1) / 2, scores[r, c])


def register_cbers():
    """Estimate a translation only. The December check never affects the fit."""
    import shapely

    banks = frame.hydrography()["osm_bank"]
    inv = Transformer.from_crs(32632, 6933, always_xy=True)
    jan, affine = load(acq.PAN_SCENES[1], "pan")
    dec, other_affine = load(acq.PAN_SCENES[-1], "pan")
    if affine != other_affine or jan.shape != dec.shape:
        raise ValueError("Landsat anchor grids differ")
    references = {"fit_Jan25": _texture(jan), "check_Dec27": _texture(dec)}
    offsets, rows = {}, []
    for scene, band in ((PAN5, "BAND1"), (PAN10, "BAND3")):
        data, tx = load(scene, band)
        texture = _texture(_on_grid(data, tx, affine, jan.shape, resampling=Resampling.average))
        matched = {name: [] for name in references}
        # Smaller disjoint 900 m chips leave more independent December checks
        # after removing low-texture, obscured and river-adjacent locations.
        for i, r in enumerate(range(52, 746, 66)):
            for j, c in enumerate(range(52, 746, 66)):
                xy = affine * (c + 30, r + 30)
                # Avoid the river and major bar movements as control features.
                if banks.distance(shapely.Point(inv.transform(*xy))) < 850:
                    continue
                role = "fit_Jan25" if (i + j) % 2 == 0 else "check_Dec27"
                dx, dy, score = _peak(texture[r:r+60, c:c+60], references[role][r-32:r+92, c-32:c+92])
                rows.append({"scene": scene, "role": role, "utm_e": xy[0], "utm_n": xy[1],
                             "shift_e_m": round(float(15 * dx), 2), "shift_n_m": round(float(-15 * dy), 2),
                             "correlation": round(float(score), 4), "usable": int(score >= .25)})
                if score >= .25:
                    matched[role].append((15 * dx, -15 * dy))
        fit = np.asarray(matched["fit_Jan25"])
        check = np.asarray(matched["check_Dec27"])
        if min(len(fit), len(check)) < 5:
            raise ValueError(f"Not enough stable registration chips: {scene}, fit {len(fit)}, check {len(check)}")
        shift = np.median(fit, axis=0)
        residual = np.linalg.norm(check - shift, axis=1)
        if np.median(residual) > 15:
            raise ValueError(f"Unreliable local image registration: {scene}")
        offsets[scene] = {"fit_chips": len(fit), "check_chips": len(check),
                          "east_m": round(float(shift[0]), 2), "north_m": round(float(shift[1]), 2),
                          "check_median_relative_residual_m": round(float(np.median(residual)), 2),
                          "check_max_relative_residual_m": round(float(np.max(residual)), 2)}
    return offsets, rows


def _stretch(values, low, high):
    return np.clip((values.astype(np.float32) - low) * 255 / (high - low), 0, 255).astype(np.uint8)


def _display(rgb: np.ndarray, valid: np.ndarray) -> Image.Image:
    rgb = np.array(rgb, copy=True)
    if rgb.ndim == 2:
        rgb = np.repeat(rgb[:, :, None], 3, axis=2)
    r, c = np.where(~valid)
    rgb[r, c] = np.where(((r + c) % 9 < 2)[:, None], [91, 103, 115], [48, 57, 70])
    return Image.fromarray(rgb)


@dataclass
class View:
    key: str
    title: str
    capture: str
    scene: str
    credit: str
    affine: rasterio.Affine
    image: Image.Image
    valid: np.ndarray
    note: str

    def sample(self, x, y, *, neighbourhood=False):
        r, c = rasterio.transform.rowcol(self.affine, x, y)
        if neighbourhood:
            support = uniform_filter(self.valid.astype(np.float32), 5, mode="constant")
            return np.where(self.valid[r, c], support[r, c], 0.)
        return self.valid[r, c]

    def export(self) -> dict:
        folder = WEB / "images"
        folder.mkdir(parents=True, exist_ok=True)
        jpg = folder / (self.key + ".jpg")
        self.image.save(jpg, quality=91, subsampling=0)
        a = self.affine
        coords = (a.a, a.d, a.b, a.e, *(a * (.5, .5)))
        jpg.with_suffix(".jgw").write_text("".join(f"{v:.8f}\n" for v in coords), encoding="ascii", newline="\n")
        jpg.with_suffix(".prj").write_text(rasterio.CRS.from_epsg(32632).to_wkt() + "\n", encoding="ascii", newline="\n")
        return {"key": self.key, "title": self.title, "capture": self.capture, "scene": self.scene,
                "credit": self.credit, "left": a.c, "top": a.f, "gsd": a.a, "note": self.note}


def _cbers_views(registration):
    views = []
    for scene, bands in ((PAN5, ["BAND1"]), (PAN10, ["BAND4", "BAND3", "BAND2"])):
        shift = registration[scene]
        planes = [load(scene, name) for name in bands]
        if len({p[1] for p in planes}) != 1:
            raise ValueError("CBERS multispectral channels have different grids")
        origin = rasterio.Affine.translation(shift["east_m"], shift["north_m"]) * planes[0][1]
        raw = [p[0] for p in planes]
        if scene == PAN5:
            rgb = _stretch(raw[0], 68, 168)
            key, title = "CB5", "CBERS-4 · pan"
        else:
            rgb = np.dstack([_stretch(raw[0], 60, 162), _stretch(raw[1], 62, 160), _stretch(raw[2], 83, 173)])
            key, title = "CB10", "CBERS-4 · NIR / red / green"
        valid = np.logical_and.reduce([b > 0 for b in raw])
        views.append(View(key, title, "2018-03-20", scene, CB_CREDIT, origin, _display(rgb, valid), valid,
                          "Dry · haze, cloud, shadow and sand bars. Approximate alignment only; check edges."))
    return views


def _landsat_view(scene: str) -> View:
    dt = date.fromisoformat(scene.split("_")[3])
    key = dt.strftime("%m%d")
    sensor = "Landsat 8" if scene.startswith("LC08") else "Landsat 7"
    if "_01_" in scene:
        values, affine = load(scene, "pan")
        rgb = _stretch(values, *np.percentile(values[values > 0], [1, 99]))
        valid = values > 0
        name = sensor + " · pan C1"
        note = "Unmasked legacy Level 1. Inspect clouds and shadow; not a date-matched C2 pixel."
        key = "P" + key
    else:
        qa, affine = load(scene, "qa_pixel")
        bands = {band: load(scene, band) for band in acq.OPTICAL}
        if any(a != affine for _, a in bands.values()):
            raise ValueError(f"Non-coincident C2 bands: {scene}")
        valid = acq.qa_clear(qa, scene.startswith("LC08")) & (bands["qa_radsat"][0] == 0)
        reflectance = {}
        for name in ("blue", "green", "red", "nir08", "swir16"):
            values = bands[name][0]
            valid &= values > 0
            reflectance[name] = values.astype(np.float64) * .0000275 - .2
        # A conservative display veto for bright haze/cloud missed by QA.
        # This flag is not used to identify water or any other class.
        valid &= (reflectance["blue"] >= 0) & (reflectance["blue"] < .18)
        rgb = np.dstack([_stretch(reflectance[k], 0, top) for k, top in
                         (("swir16", .42), ("nir08", .48), ("red", .26))])
        name = sensor + " · SWIR / NIR / red · " + scene[-2:]
        note = "Hatching: missing or screened. Residual haze and ETM+ scan gaps limit interpretation."
        key = "L" + key
    if dt.month in (5, 12):
        note = "Outside study windows · context only. " + note
    if scene.endswith("T2"):
        note = "Tier 2 · poor geometry / cloud risk. Excluded from paired support. " + note
    return View(key, name, dt.isoformat(), scene, LIGHT, affine, _display(rgb, valid), valid, note)


def _palsar_view():
    xml = ET.parse(acq.RAW / "catalogue" / (acq.PALSAR + ".xml"))
    epoch = date.fromisoformat(xml.findtext(".//ZeroReferenceDate"))
    times = {node.text[:10] for node in xml.findall(".//StartTime")}
    day, origin = load(acq.PALSAR, "date")
    mask = load(acq.PALSAR, "mask")[0]
    dates = {int(n): (epoch + timedelta(days=int(n))).isoformat() for n in np.unique(day)}
    if not set(dates.values()) <= times:
        raise ValueError("Per-pixel PALSAR observation times disagree with acquisition XML")
    hh, hv = [20 * np.log10(np.maximum(load(acq.PALSAR, b)[0].astype(float), 1)) - 83 for b in ("HH", "HV")]
    affine = rasterio.Affine(25, 0, 419900, 0, -25, 678100)
    def warp(array):
        return _on_grid(array, origin, affine, (480, 480), source_crs="EPSG:4326")
    rgb = np.dstack([_stretch(warp(hh), -25, -4), _stretch(warp(hv), -32, -8), _stretch(warp(hh - hv), 2, 16)])
    usable = np.isin(warp(mask), (50, 255))
    view = View("ALOS", "PALSAR-2 · HH / HV / difference", "August 2018", acq.PALSAR, JAXA_CREDIT,
                affine, _display(rgb, usable), usable,
                "Wet · mosaic; capture date is for the centre only. L-band structure and texture are contextual.")
    return view, (day, mask, dates, origin)


def build_views():
    offsets, chips = register_cbers()
    radar, metadata = _palsar_view()
    catalogue = frame.read_json(acq.RAW / "catalogue/landsat_stac.json")["features"]
    ids = {i["id"].split("_")[3]: i["id"] for i in catalogue}
    views = _cbers_views(offsets) + [radar]
    views += [_landsat_view(ids[d]) for d in acq.L2_DATES]
    views += [_landsat_view(i) for i in acq.PAN_SCENES]
    return {v.key: v for v in views}, metadata, offsets, chips


def seasonal(views, wet: bool) -> list[View]:
    months = {7, 8, 9, 10} if wet else {1, 2, 3}
    return [v for v in views.values() if v.key.startswith("L") and v.scene.endswith("T1")
            and date.fromisoformat(v.capture).month in months]


def support_grid(views):
    r, c = np.indices(frame.SHAPE)
    x, y = TO_UTM.transform(*(frame.TRANSFORM * (c.ravel() + .5, r.ravel() + .5)))
    coverage = [np.logical_or.reduce([v.sample(x, y) for v in seasonal(views, wet)]) for wet in (False, True)]
    return (coverage[0] & coverage[1]).reshape(frame.SHAPE)


def annotate(sites: list[dict], views, metadata):
    x = np.asarray([float(site["x"]) for site in sites])
    y = np.asarray([float(site["y"]) for site in sites])
    e, n = TO_UTM.transform(x, y)
    day, mask, dates, origin = metadata
    r, c = rasterio.transform.rowcol(origin, *TO_WGS.transform(x, y))
    pan = load(PAN5, "BAND1")[0]
    pr, pc = rasterio.transform.rowcol(views["CB5"].affine, e, n)
    # Bright sand can trigger this flag as well as clouds. Never treat
    # unflagged pixels as certified clear or low DN as proof of water.
    bright = uniform_filter((pan >= 155).astype(np.float32), 31)[pr, pc] > .10
    valid = {v.key: v.sample(e, n, neighbourhood=True) for v in views.values()}
    all_support = {}
    for wet in (False, True):
        options = seasonal(views, wet)
        scores = np.stack([valid[v.key] for v in options])
        all_support["wet" if wet else "dry"] = (options, scores)
    for i, site in enumerate(sites):
        site["utm32n_e"] = round(float(e[i]), 3)
        site["utm32n_n"] = round(float(n[i]), 3)
        site["cbers_20180320"] = "bright_neighbourhood_check" if bright[i] else "manual_cloud_shadow_check"
        site["palsar_capture_date"] = dates[int(day[r[i], c[i]])]
        site["palsar_quality"] = "usable_context" if mask[r[i], c[i]] in (50, 255) else "masked"
        for season, (options, scores) in all_support.items():
            good = [v.capture for j, v in enumerate(options) if scores[j, i] > 0]
            site[season + "_t1_dates"] = ";".join(good)
            site[season + "_display"] = options[int(scores[:, i].argmax())].key if good else ""
            site[season + "_best_5x5"] = int(round(25 * scores[:, i].max()))
        site["paired_t1"] = int(bool(site["dry_display"] and site["wet_display"]))
        site["clear_views"] = ";".join(k for k, arr in valid.items() if arr[i] > 0)
    return {key: {"original_supported": int((arr[:150] > 0).sum()), "all_supported": int((arr > 0).sum())}
            for key, arr in valid.items()}
