"""Write configs/<id>.json for one GGUF file, with its size and sha256 from the Hugging Face API.

    python3 -m lleval.make_config <repo> <file.gguf> --like configs/<existing>.json [--id ID]

Settings other than the file (sampling, template kwargs, server args, token limits) are copied from --like.
"""
import argparse
import json
import urllib.request

from lleval.common import ROOT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("file")
    ap.add_argument("--like", required=True)
    ap.add_argument("--id")
    a = ap.parse_args()
    with urllib.request.urlopen("https://huggingface.co/api/models/%s/tree/main" % a.repo, timeout=30) as r:
        entry = next(f for f in json.load(r) if f["path"] == a.file)
    cfg = json.loads((ROOT / a.like).read_text())
    cfg["id"] = a.id or a.file[:-len(".gguf")].lower()
    cfg["source"] = "https://huggingface.co/" + a.repo
    cfg["gguf"] = {"url": "https://huggingface.co/%s/resolve/main/%s" % (a.repo, a.file), "file": a.file,
                   "sha256": entry["lfs"]["oid"], "bytes": entry["size"]}
    out = ROOT / "configs" / (cfg["id"] + ".json")
    out.write_text(json.dumps(cfg, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    main()
