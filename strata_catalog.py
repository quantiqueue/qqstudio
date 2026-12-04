"""qqstudio: print Strata's model catalog for this computer as JSON (run with Strata's own Python).

    python strata_catalog.py <Strata Terminal folder>

Uses the Terminal's own catalog code (strata_cli/launch/catalog.py, the list `strata launch` and the Strata app show),
so the sizes, the fit words and what is installed match what Strata itself would say. Prints one JSON object:
{"ok": true, "rows": [...], "computer": "...", "unavailable": [...]} or {"ok": false, "error": "..."}.
"""
import json
import sys


HF_BASE = r"https?://huggingface\.co/([^/]+/[^/]+)/resolve/[^/]+/?(.*)$"


def inkling_files(r) -> list:
    """Inkling-2-Mini (Strata 0.1.65+): one file per size, either Strata's own .strata build or an Unsloth GGUF, from the
    repos Strata downloads them from (data/inkling-sources.json). The .strata sizes' picture reader (Inkling-2-Mini-Vision.strata)
    and the GGUFs' DSpark drafter are optional extras ("extra": not part of the set; Strata finds them beside the model)."""
    import re
    from strata_control import inkling_family
    name = inkling_family.build_file(r.model)
    src = (inkling_family.sources_for(name) or [{}])[0]
    m = re.match(HF_BASE, src.get("base") or "")
    if not m:
        return []
    repo, sub = m.group(1), (m.group(2).strip("/") + "/" if m.group(2).strip("/") else "")
    sha = lambda n: [inkling_family.sha256_of(n)] if inkling_family.sha256_of(n) else []
    out = [{"repo": repo, "path": sub + name, "sizes": [inkling_family.size_of(name)], "shas": sha(name), "family": r.family, "model": r.model}]
    # a GGUF size reads pictures with the repo's own mmproj (Strata takes it from beside the model); a .strata size with the Vision shard
    extras = [inkling_family.DSPARK_GGUF_FILE] if inkling_family.is_gguf_build(r.model) else [inkling_family.VISION_FILE]
    for x in extras:
        xs = (inkling_family.sources_for(x) or [{}])[0]
        xm = re.match(HF_BASE, xs.get("base") or "")
        if xm:
            xsub = xm.group(2).strip("/") + "/" if xm.group(2).strip("/") else ""
            out.append({"repo": xm.group(1), "path": xsub + x, "sizes": [inkling_family.size_of(x)], "shas": sha(x), "family": r.family,
                        "model": r.model, "extra": "vision" if x == inkling_family.VISION_FILE else "drafter"})
    return out


def own_module_files(mod, r) -> list:
    """Families Strata keeps in a module of their own (strata_control/<x>_family.py) with the same helpers as Inkling's:
    Qwen4-35B-A3B (0.1.74) and Ling-3.2-Air (0.1.73). A .strata build is one file from the family's download source
    (data/<x>-sources.json), with the Vision shard and the MTP sidecar beside it as optional extras. Qwen4's Unsloth
    GGUF quants (GGUF_QUANTS) are two shards from Unsloth's repo, with the repo's mmproj as the extra. Files Strata
    fetches itself when it downloads the model (Qwen4's PLE tables) are listed as extras too ("ple"): with your own file
    (`--model-path`) Strata downloads nothing, so the table the PC's plan needs must be beside the model (see needs_of).
    The Loop file isn't listed (off by default)."""
    import re
    pin = lambda n: ([mod.size_of(n)] if mod.size_of(n) else [], [mod.sha256_of(n)] if mod.sha256_of(n) else [])
    quants = getattr(mod, "GGUF_QUANTS", None) or {}
    if r.model in quants:
        files, remote = mod.gguf_files(r.model), mod.gguf_remote(r.model)
        out = []
        for role in ("shard1", "shard2", "mmproj"):
            name, size, sha = files[role]
            # shard 2 is the same bytes in every quant's folder: list this quant's own copy, matched by its hash
            path = remote[role] if role != "shard2" else r.model + "/" + name.replace(mod.GGUF_BUILD, r.model)
            e = {"repo": mod.GGUF_REPO, "path": path, "sizes": [size], "shas": [sha] if sha else [], "family": r.family, "model": r.model}
            if role == "mmproj":
                e["extra"] = "vision"
            out.append(e)
        return out
    try:
        srcs = mod.sources()
    except Exception:                           # noqa: BLE001
        srcs = []
    m = next((x for x in (re.match(HF_BASE, s.get("base") or "") for s in srcs) if x), None)
    if not m:
        return []
    repo, sub = m.group(1), (m.group(2).strip("/") + "/" if m.group(2).strip("/") else "")
    name = mod.build_file(r.model)
    sizes, shas = pin(name)
    out = [{"repo": repo, "path": sub + name, "sizes": sizes, "shas": shas, "family": r.family, "model": r.model}]
    xs = [(getattr(mod, "VISION_FILE", None), "vision"), (getattr(mod, "MTP_FILE", None), "drafter")]
    xs += [(n, "ple") for n in (getattr(mod, "PLE_FILES", None) or {}).values()]
    for x, kind in xs:
        if x:
            sizes, shas = pin(x)
            out.append({"repo": repo, "path": sub + x, "sizes": sizes, "shas": shas, "family": r.family, "model": r.model, "extra": kind})
    return out


def needs_of(cat, hw, mod, r) -> list:
    """Files a size can't start without that Strata won't fetch for a model you give it yourself (--model-path): for
    Qwen4-35B-A3B's .strata builds, the PLE table and the tokenizer's four files (setup falls back to copies in its
    tests/data/qwen4 for three of them, but the released Control has no tests folder; without them setup only warns
    and the engine then stops). Which PLE table (Q4 or Q8_0) is Strata's own rule for this PC (qwen4_fit.advise, as
    setup asks it); `--ple q4|q8` picks one instead. A need with `files` names them directly: {what, repo, dirs (where
    Strata looks, relative to the model's folder), files: [{file, size, sha, path}]}. [] for every other size."""
    import re
    ple = getattr(mod, "PLE_FILES", None)
    if not ple or r.model not in getattr(mod, "BUILDS", ()):
        return []
    out = []
    tdir, pins = getattr(mod, "TOKENIZER_DIR", None), getattr(mod, "TOKENIZER_FILES", None) or {}
    m = next((x for x in (re.match(HF_BASE, s.get("base") or "") for s in mod.sources()) if x), None)
    if tdir and pins and m:
        sub = m.group(2).strip("/") + "/" if m.group(2).strip("/") else ""
        out.append({"what": "tokenizer", "repo": m.group(1), "dirs": ["", tdir + "/"],
                    "files": [{"file": n, "size": p[0], "sha": p[1], "path": f"{sub}{tdir}/{n}"} for n, p in pins.items()]})
    from strata_control import qwen4_fit
    comp = cat.computer() if hasattr(cat, "computer") else None
    gpus = list(hw.get("gpus") or [])
    unified = any(g.get("unified_gb") for g in gpus)
    vram = None if unified else (float(getattr(comp, "main_vram_gb", 0) or 0) or None)
    ram = float(hw.get("ram_gb") or (gpus[0].get("unified_gb") if unified else 0) or 0)
    try:
        backend = cat.engine_backend()
    except Exception:                           # noqa: BLE001
        backend = "metal" if unified else None
    pick = qwen4_fit.advise(vram, ram, unified=unified, build=r.model, backend=backend)["ple"]
    return [{"what": "PLE table", "file": ple[pick], "flag": "--ple", "choices": {k.lower(): v for k, v in ple.items()}}] + out


def own_path_files(setup, fam, r) -> list:
    """Qwen3.6-35B-A3B and the other own-path families (setup.OWN_PATH_FAMILIES, which Strata's model feed also fills): one GGUF
    per size, read in place by the engine, with the family's picture reader (mmproj) beside it as an optional extra. The names,
    folders and pins are the ones Strata's own installer uses (install_own_path: fam["file"], fam["hf"], fam["sha256"])."""
    import re

    def entry(base, name, extra=None):
        m = re.match(r"https?://[^/]+/([^/]+/[^/]+)/resolve/[^/]+/?(.*)$", base)
        if not m or not name:
            return None
        sub = m.group(2).strip("/")
        pin = (fam.get("sha256") or {}).get(name) or setup.file_pin(base + name)
        e = {"repo": m.group(1), "path": (sub + "/" if sub else "") + name, "sizes": [pin[0]] if pin else [],
             "shas": [pin[1]] if pin and len(pin) > 1 and pin[1] else [], "family": r.family, "model": r.model}
        if extra:
            e["extra"] = extra
        return e

    base = fam["hf"].format(q=r.model)
    out = [entry(base, fam["file"].format(q=r.model))]
    if fam.get("mmproj"):
        out.append(entry(fam.get("mmproj_hf") or base, fam["mmproj"], "vision"))
    return [e for e in out if e]


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    sys.path.insert(0, root)
    real = sys.stdout
    sys.stdout = sys.stderr                     # the catalog code may print; only our JSON goes to stdout
    try:
        from strata_cli.launch.catalog import Catalog
        cat = Catalog()
        hw = cat.hardware()
        rows = [{
            "family": r.family, "familyTitle": r.family_title, "model": r.model, "id": r.id, "title": r.title,
            "about": r.about, "downloadGb": r.download_gb, "needVramGb": r.need_vram_gb, "needRamGb": r.need_ram_gb,
            "spillGb": r.spill_gb, "verdict": r.verdict, "words": r.words, "experimental": r.experimental,
            "images": r.images, "installed": r.installed, "recommended": r.recommended,
        } for r in cat.rows(hw)]
        files = []                              # each size's exact files on Hugging Face: what qqstudio tags as "Strata"
        own_modules = {}                        # family -> its module, for the families Strata keeps in a module of their own
        try:
            import re
            setup = cat.strata.setup_module()
            own = getattr(setup, "OWN_PATH_FAMILIES", None) or {}
            for mname in ("qwen4_family", "ling32_family"):
                try:
                    mod = __import__("strata_control." + mname, fromlist=[mname])
                    own_modules[mod.FAMILY] = mod
                except Exception as e:          # noqa: BLE001 - an older Control without it
                    print(f"files: {mname}: {type(e).__name__}: {e}", file=sys.stderr)
            for r in cat.rows(hw):
              try:                              # one family that can't be read leaves the others' tags alone
                if r.family == "inkling-2-mini":
                    files += inkling_files(r)
                    continue
                if r.family in own_modules:
                    files += own_module_files(own_modules[r.family], r)
                    continue
                if r.family in own:
                    files += own_path_files(setup, own[r.family], r)
                    continue
                fam = setup.FAMILIES.get(r.family) or {}
                if "hf" not in fam:             # not GGUF files on the Hub (NVFP4 packs): not something a GGUF search finds
                    continue
                base = setup.model_hf(fam, r.model)
                m = re.match(r"https?://[^/]+/([^/]+/[^/]+)/resolve/[0-9a-f]+/(.*)$", base)
                if not m:
                    continue
                for i in range(1, setup.model_shards(fam, r.model) + 1):
                    name = setup.model_file(fam, r.model, i)
                    pin = setup.file_pin(base + name)
                    # every size Strata accepts for this file: its pin, and the other layouts it also knows (sha256_alt:
                    # e.g. UD-Q4_K_XL re-uploaded at another commit)
                    alts = list((fam.get("sha256_alt") or {}).get(name, []))
                    sizes = ([pin[0]] if pin else []) + [alt[0] for alt in alts]
                    # the SHA-256 of each accepted file: qqstudio also finds a pinned file the uploader has moved or renamed
                    shas = [x[1] for x in ([pin] if pin else []) + alts if len(x) > 1 and x[1]]
                    files.append({"repo": m.group(1), "path": m.group(2) + name, "sizes": sizes, "shas": shas,
                                  "family": r.family, "model": r.model})
              except Exception as e:            # noqa: BLE001
                print(f"files: {r.family} {r.model}: {type(e).__name__}: {e}", file=sys.stderr)
        except Exception as e:                  # noqa: BLE001 - tags are a convenience; the list still shows
            files = []
            print(f"files: {type(e).__name__}: {e}", file=sys.stderr)
        for row, r in zip(rows, cat.rows(hw)):
            if r.family in own_modules:
                try:
                    need = needs_of(cat, hw, own_modules[r.family], r)
                    if need:
                        row["needs"] = need
                except Exception as e:          # noqa: BLE001 - no note is better than a wrong one
                    print(f"needs: {r.family} {r.model}: {type(e).__name__}: {e}", file=sys.stderr)
        try:
            computer = cat.computer().line()
        except Exception:                       # a label only
            computer = ""
        out = {"ok": True, "rows": rows, "files": files, "computer": computer,
               "unavailable": [{"title": t, "reason": w} for t, w in cat.unavailable(hw)]}
    except Exception as e:                      # noqa: BLE001 - said to the user as one line
        out = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    finally:
        sys.stdout = real
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
