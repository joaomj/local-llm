"""Write configs/<id>.json for one MLX model repository, pinned to its current revision.

    python3 -m lleval.make_config <repo> --like configs/<existing>.json [--id ID]

Settings other than the model (sampling, template kwargs, server args, token limits) are copied from --like.
"""
import argparse
import json
import urllib.request

from lleval.common import ROOT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--like", required=True)
    ap.add_argument("--id")
    a = ap.parse_args()
    with urllib.request.urlopen("https://huggingface.co/api/models/%s/revision/main" % a.repo, timeout=30) as r:
        revision = json.load(r)["sha"]
    cfg = json.loads((ROOT / a.like).read_text())
    cfg["id"] = a.id or a.repo.split("/")[-1].lower()
    cfg["source"] = "https://huggingface.co/" + a.repo
    cfg["mlx"] = {"repo": a.repo, "revision": revision}
    out = ROOT / "configs" / (cfg["id"] + ".json")
    out.write_text(json.dumps(cfg, indent=2) + "\n")
    print(out)


if __name__ == "__main__":
    main()
