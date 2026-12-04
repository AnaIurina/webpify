#!/usr/bin/env python3
"""webpify: compress images to WebP with SEO-friendly file names.

Sources are never modified. Run `webpify --help` for usage.
"""
import argparse
import io
import os
import re
import sys
import unicodedata

try:
    from PIL import Image, ImageChops, ImageCms, ImageOps, ImageStat
except ImportError:
    sys.exit("webpify needs Pillow: python3 -m pip install --user pillow")

Image.MAX_IMAGE_PIXELS = 500_000_000

EXTS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
DEFAULT_QUALITY = 85
DEFAULT_MAX = 1600
DEFAULT_TRIM = 3.0
BG_TOLERANCE = 12      # per channel; absorbs JPEG noise around a flat background
ALPHA_TOLERANCE = 8
NAME_RE = re.compile(r"^[a-z0-9]+(?:[-_][a-z0-9]+)*$")

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "є": "ye", "і": "i", "ї": "yi", "ґ": "g",
}


class Fail(Exception):
    pass


def nfc(s):
    return unicodedata.normalize("NFC", s)


def key(path):
    return nfc(os.path.realpath(path))


def slugify(text):
    text = "".join(TRANSLIT.get(c, c) for c in nfc(text).lower())
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def resolve(path):
    """Find a path whose name may be stored in another Unicode normal form."""
    if os.path.exists(path):
        return path
    parent, name = os.path.split(path)
    if not name or parent == path:
        return None
    parent = resolve(parent) if parent else "."
    if parent is None or not os.path.isdir(parent):
        return None
    for entry in os.listdir(parent):
        if nfc(entry) == nfc(name):
            return os.path.join(parent, entry)
    return None


def parse_options(text, where):
    opts = {}
    for tok in filter(None, re.split(r"[\s,;]+", text.strip())):
        try:
            if tok in ("white", "alpha", "lossless"):
                opts[tok] = True
            elif tok == "trim":
                opts["trim"] = None
            elif tok.startswith("trim="):
                opts["trim"] = float(tok[5:])
            elif tok.isdigit():
                opts["edge"] = int(tok)
            elif tok.startswith("edge="):
                opts["edge"] = int(tok[5:])
            else:
                raise ValueError
        except ValueError:
            raise Fail("%s: unknown option %r (use white, alpha, lossless, "
                       "trim, trim=N, edge=N or a bare N)" % (where, tok))
    if opts.get("white") and opts.get("alpha"):
        raise Fail("%s: white and alpha exclude each other" % where)
    return opts


def read_names(tsv):
    base = os.path.dirname(os.path.abspath(tsv))
    entries, errors = [], []
    with open(tsv, encoding="utf-8-sig") as fh:
        for n, line in enumerate(fh, 1):
            line = line.rstrip("\r\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            where = "%s:%d" % (os.path.basename(tsv), n)
            cols = line.split("\t")
            if len(cols) < 2 or len(cols) > 3:
                errors.append("%s: expected 2 or 3 tab-separated columns" % where)
                continue
            src, name = cols[0].strip(), cols[1].strip()
            if name.lower().endswith(".webp"):
                name = name[:-5]
            if not NAME_RE.match(name):
                errors.append("%s: bad name %r (lowercase a-z, 0-9, - and _)" % (where, name))
                continue
            path = resolve(os.path.join(base, src))
            if path is None or not os.path.isfile(path):
                errors.append("%s: file not found: %s" % (where, src))
                continue
            try:
                opts = parse_options(cols[2], where) if len(cols) == 3 else {}
            except Fail as e:
                errors.append(str(e))
                continue
            entries.append((path, name, opts))
    if errors:
        raise Fail("\n".join(errors))
    return base, entries


def walk(folder, skip):
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs
                         if not d.startswith(".") and d.lower() != "webp"
                         and key(os.path.join(root, d)) != skip)
        for f in sorted(files):
            if not f.startswith(".") and os.path.splitext(f)[1].lower() in EXTS:
                yield os.path.join(root, f)


def pick_out_dir(args, names_base):
    if args.out:
        return os.path.abspath(args.out)
    dirs = [p for p in args.inputs if os.path.isdir(p)]
    if len(args.inputs) == 1 and dirs:
        return os.path.join(os.path.abspath(dirs[0]), "webp")
    if not args.inputs and names_base:
        return os.path.join(names_base, "webp")
    parents = {os.path.dirname(os.path.abspath(p)) for p in args.inputs if not os.path.isdir(p)}
    if not dirs and len(parents) == 1:
        return os.path.join(parents.pop(), "webp")
    raise Fail("several inputs in different folders: choose the output folder with -o")


def plan(args):
    names_base, named = read_names(args.names) if args.names else (None, [])
    out_dir = pick_out_dir(args, names_base)
    skip = key(out_dir)

    jobs, seen, errors = [], {}, []
    for path, name, opts in named:
        k = key(path)
        if k in seen:
            errors.append("listed twice in %s: %s" % (args.names, path))
            continue
        seen[k] = len(jobs)
        jobs.append([path, name, opts])

    for item in args.inputs:
        if os.path.isdir(item):
            found = list(walk(item, skip))
        elif os.path.isfile(item):
            found = [item]
        else:
            errors.append("not found: %s" % item)
            continue
        for path in found:
            k = key(path)
            if k in seen:
                continue
            name = slugify(os.path.splitext(os.path.basename(path))[0])
            if not name:
                errors.append("cannot make a name from %s: list it in --names" % path)
                continue
            seen[k] = len(jobs)
            jobs.append([path, name, {}])

    if not jobs and not errors:
        errors.append("no images found")

    by_name = {}
    for path, name, _ in jobs:
        by_name.setdefault(name, []).append(path)
    for name, paths in by_name.items():
        if len(paths) > 1:
            errors.append("%s.webp would come from several files:\n    %s"
                          % (name, "\n    ".join(paths)))
        elif key(os.path.join(out_dir, name + ".webp")) in seen:
            errors.append("%s.webp would overwrite a source file" % name)

    if errors:
        raise Fail("\n".join(errors))
    return out_dir, jobs


def load(path):
    im = Image.open(path)
    notes = []
    if getattr(im, "n_frames", 1) > 1:
        notes.append("first frame only")
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)

    if im.mode == "CMYK":
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            im = ImageCms.profileToProfile(im, src, ImageCms.createProfile("sRGB"),
                                           outputMode="RGB")
        except Exception:
            im = im.convert("RGB")
        icc = None
    elif im.mode in ("I", "I;16", "I;16B", "I;16L"):
        im = im.convert("I").point(lambda v: v / 257).convert("L")

    has_alpha = im.mode in ("RGBA", "LA", "PA", "RGBa", "La") or "transparency" in im.info
    im = im.convert("RGBA" if has_alpha else "RGB")
    return im, icc, notes


def flatten(im):
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bg.paste(im, mask=im.getchannel("A"))
    return bg


def corner_colors(im):
    w, h = im.size
    s = max(1, min(w, h) // 100)
    boxes = [(0, 0, s, s), (w - s, 0, w, s), (0, h - s, s, h), (w - s, h - s, w, h)]
    return [tuple(round(v) for v in ImageStat.Stat(im.crop(b)).mean) for b in boxes]


def content_box(im):
    """Box of everything that differs from a flat background, or None."""
    corners = corner_colors(im)
    if im.mode == "RGBA" and all(c[3] <= ALPHA_TOLERANCE for c in corners):
        mask = im.getchannel("A").point(lambda v: 255 if v > ALPHA_TOLERANCE else 0)
        return mask.getbbox()
    rgb = im.convert("RGB")
    ref = corners[0][:3]
    if any(abs(a - b) > BG_TOLERANCE for c in corners for a, b in zip(c[:3], ref)):
        return None
    bg = tuple(round(sum(c[i] for c in corners) / 4) for i in range(3))
    r, g, b = ImageChops.difference(rgb, Image.new("RGB", rgb.size, bg)).split()
    diff = ImageChops.lighter(ImageChops.lighter(r, g), b)
    return diff.point(lambda v: 255 if v > BG_TOLERANCE else 0).getbbox()


def even(x):
    n = int(round(x))
    return n - n % 2 if n >= 2 else max(n, 1)


def convert(path, dst, opts, args):
    im, icc, notes = load(path)
    w0, h0 = im.size

    if im.mode == "RGBA":
        if im.getchannel("A").getextrema()[0] == 255:
            im = im.convert("RGB")
        elif opts.get("white") or (args.white and not opts.get("alpha")):
            im = flatten(im)
        else:
            notes.append("alpha")

    edge = opts.get("edge", 0)
    if edge:
        w, h = im.size
        if w <= 2 * edge or h <= 2 * edge:
            raise Fail("edge=%d is larger than the image" % edge)
        im = im.crop((edge, edge, w - edge, h - edge))
        notes.append("edge %dpx" % edge)

    margin = opts["trim"] if "trim" in opts else args.trim
    if "trim" in opts and margin is None:
        margin = args.trim if args.trim is not None else DEFAULT_TRIM
    if margin is not None:
        box = content_box(im)
        if box is None:
            notes.append("not trimmed: no flat background or no subject")
        else:
            w, h = im.size
            l, t, r, b = box
            m = round(max(r - l, b - t) * margin / 100)
            box = (max(0, l - m), max(0, t - m), min(w, r + m), min(h, b + m))
            if box != (0, 0, w, h):
                im = im.crop(box)
                notes.append("trimmed")

    w, h = im.size
    scale = min(1.0, args.max / max(w, h)) if args.max else 1.0
    if scale < 1:
        size = (even(w * scale), even(h * scale))
        if im.mode == "RGBA":
            im = im.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")
        else:
            im = im.resize(size, Image.LANCZOS)
    elif w % 2 or h % 2:
        im = im.crop((0, 0, even(w), even(h)))

    lossless = args.lossless or opts.get("lossless")
    kw = {"method": 6}
    if lossless:
        kw.update(lossless=True, quality=100)
        notes.append("lossless")
    else:
        kw["quality"] = args.quality
    if icc:
        kw["icc_profile"] = icc

    tmp = dst + ".part"
    try:
        im.save(tmp, "WEBP", **kw)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return (w0, h0), im.size, notes


def human(n):
    if n >= 1e6:
        return "%.1f MB" % (n / 1e6)
    return "%d KB" % round(n / 1e3) if n >= 1e3 else "%d B" % n


def show(path):
    rel = os.path.relpath(path)
    return path if rel.startswith("..") else rel


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="webpify",
        description="Compress images to WebP. Sources are never modified; results go "
                    "to a webp/ folder next to them (or to -o).",
        epilog="names.tsv: source<TAB>seo-name[<TAB>options], paths relative to the "
               "TSV file. Options: white, alpha, lossless, trim, trim=N, edge=N (or a "
               "bare N). Lines starting with # are comments.")
    p.add_argument("inputs", nargs="*",
                   help="image files and/or folders (searched recursively, "
                        "skipping hidden and webp/ subfolders)")
    p.add_argument("--names", metavar="TSV", help="SEO names and per-file options")
    p.add_argument("-o", "--out", metavar="DIR", help="output folder")
    p.add_argument("-q", "--quality", type=int, default=DEFAULT_QUALITY,
                   help="lossy quality 0-100 (default %d)" % DEFAULT_QUALITY)
    p.add_argument("--lossless", action="store_true", help="lossless WebP for every file")
    p.add_argument("--max", type=int, default=DEFAULT_MAX,
                   help="longest side in px, never upscaled; 0 = keep size (default %d)"
                   % DEFAULT_MAX)
    p.add_argument("--white", action="store_true",
                   help="fill transparency with white (default: keep real transparency)")
    p.add_argument("--trim", nargs="?", type=float, const=DEFAULT_TRIM, metavar="PCT",
                   help="crop a flat background around the subject, leaving PCT%% of "
                        "its size as margin (default " + "%g)" % DEFAULT_TRIM)
    p.add_argument("-n", "--dry-run", action="store_true", help="show the plan, write nothing")
    args = p.parse_args(argv)

    if not args.inputs and not args.names:
        p.error("give image files, folders or --names")
    if not 0 <= args.quality <= 100:
        p.error("--quality must be 0-100")
    if args.max < 0:
        p.error("--max must be 0 or more")

    try:
        out_dir, jobs = plan(args)
    except Fail as e:
        print("webpify: nothing written\n" + str(e), file=sys.stderr)
        return 2

    print("-> %s" % show(out_dir))
    if args.dry_run:
        for path, name, opts in jobs:
            extra = " ".join(k if v is True or v is None else "%s=%s" % (k, v)
                             for k, v in opts.items())
            print("  %s -> %s.webp %s" % (show(path), name, extra))
        return 0

    os.makedirs(out_dir, exist_ok=True)
    total_in = total_out = 0
    failed = []
    width = max(len(name) for _, name, _ in jobs) + 5
    for path, name, opts in jobs:
        dst = os.path.join(out_dir, name + ".webp")
        try:
            (w0, h0), (w1, h1), notes = convert(path, dst, opts, args)
        except Exception as e:
            failed.append(path)
            print("  %-*s FAILED: %s" % (width, name + ".webp", e))
            continue
        a, b = os.path.getsize(path), os.path.getsize(dst)
        total_in += a
        total_out += b
        if b > a:
            notes.append("LARGER than source")
        print("  %-*s %5dx%-5d -> %5dx%-5d %8s -> %7s  %s"
              % (width, name + ".webp", w0, h0, w1, h1, human(a), human(b), ", ".join(notes)))

    done = len(jobs) - len(failed)
    if done:
        print("%d file%s: %s -> %s (-%d%%)" % (done, "" if done == 1 else "s", human(total_in),
                                              human(total_out),
                                              round(100 - 100 * total_out / total_in)))
    if failed:
        print("%d failed" % len(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
