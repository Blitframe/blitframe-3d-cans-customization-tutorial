import argparse
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
EXPORT = ROOT / "export"
API = "https://blitframe.codeartworks.com/v1"
KEY_FILE = Path.home() / ".blitframe" / "api_key.txt"
STATE = ROOT / "cloud_project.json"
PROJECT_NAME = "Can Customize"

session = requests.Session()


def call(method, path, **kw):
    r = session.request(method, API + path, timeout=(15, 300), **kw)
    if r.status_code >= 400:
        try:
            e = r.json()
        except ValueError:
            e = {}
        raise RuntimeError("%s %s -> %d %s: %s" % (method, path, r.status_code, e.get("code"), e.get("message", r.text[:300])))
    return r.json() if r.content else None


def rgb(c):
    return [c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, 1]


def layer(layers, name):
    for l in layers:
        if l.get("nm") == name:
            return l
    raise KeyError(name)


def asset(data, name):
    for a in data["assets"]:
        if a.get("nm") == name:
            return a
    raise KeyError(name)


def set_effect_color(l, match_name, color):
    for e in l["ef"]:
        for p in e["ef"]:
            if p.get("mn") == match_name:
                p["v"]["k"] = rgb(color)
                return
    raise KeyError(match_name)


def build(v):
    data = json.loads((EXPORT / "data.json").read_text(encoding="utf8"))
    material = asset(data, "CanMaterial_Custom")
    brand = layer(material["layers"], "Brand Logo")
    for a in data["assets"]:
        if a.get("id") == brand["refId"]:
            a["p"] = v["brandImage"]
    set_effect_color(layer(material["layers"], "Base Color"), "ADBE Fill-0002", v["canColor"])
    wall = layer(data["layers"], "Wall")
    set_effect_color(wall, "ADBE Ramp-0002", v["bgCenterColor"])
    set_effect_color(wall, "ADBE Ramp-0004", v["bgEdgeColor"])
    text = layer(asset(data, "Headline Text")["layers"], "Headline")["t"]["d"]["k"][0]["s"]
    text["t"] = v["bgText"]
    text["fc"] = [round(c / 255.0, 3) for c in v["bgTextColor"]]
    return data


def upload(file):
    up = call("POST", "/uploads", json={"fileName": file.name, "sizeBytes": file.stat().st_size})
    with open(file, "rb") as f:
        requests.put(up["url"], data=f, timeout=(15, 600)).raise_for_status()
    up = call("POST", "/uploads/%s/complete" % up["id"], headers={"Prefer": "wait=30"})
    while up["status"] in ("open", "processing"):
        up = call("GET", "/uploads/%s" % up["id"], headers={"Prefer": "wait=30"})
    if up["status"] != "ready":
        raise RuntimeError("upload %s %s: %s" % (file.name, up["status"], up.get("error")))
    print("uploaded", file.name)
    return up["id"]


def check(version, what):
    for w in version.get("warnings") or []:
        print("[%s] warning: %s" % (what, w))
    if not version["renderable"]:
        raise RuntimeError("%s not renderable: %s" % (what, "; ".join(str(p) for p in version["problems"])))


def ensure_project():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf8"))["projectId"]
    project = call("POST", "/projects", json={"name": PROJECT_NAME})
    files = [{"path": "images/" + f.name, "uploadId": upload(f)} for f in sorted((EXPORT / "images").iterdir()) if f.is_file()]
    files.append({"path": "data.json", "content": (EXPORT / "data.json").read_text(encoding="utf8")})
    version = call("POST", "/projects/%s/versions" % project["id"], json={"message": "Template, 3D can and brand images", "files": files})
    check(version, "main")
    STATE.write_text(json.dumps({"projectId": project["id"], "baseVersionId": version["id"]}, indent=2), encoding="utf8")
    print("project", project["id"])
    return project["id"]


def queue_variation(project_id, name, data, size):
    r = session.post(API + "/projects/%s/variations" % project_id, json={"name": name, "fromVariation": "main"}, timeout=(15, 120))
    if r.status_code >= 400 and r.status_code != 409:
        raise RuntimeError("create variation %s -> %d %s" % (name, r.status_code, r.text[:300]))
    version = call("POST", "/projects/%s/versions" % project_id, json={
        "variation": name,
        "message": "%s: brand image, colours and headline" % name,
        "files": [{"path": "data.json", "content": json.dumps(data)}],
    })
    check(version, name)
    render = call("POST", "/renders", json={"versionId": version["id"], "format": "mp4", "quality": "high", "name": name, "size": size})
    print("[%s] version=%s render=%s charged=%ss" % (name, version["id"], render["id"], render.get("chargedSeconds")))
    return render


def finish(name, render):
    while render["status"] in ("queued", "rendering"):
        render = call("GET", "/renders/" + render["id"], headers={"Prefer": "wait=50"})
    if render["status"] != "succeeded":
        error = render.get("error") or {}
        raise RuntimeError("[%s] render %s: %s: %s" % (name, render["status"], error.get("code"), error.get("message")))
    for w in render.get("warnings") or []:
        print("[%s] warning: %s" % (name, w))
    out = ROOT / "videos" / "cloud" / (name + ".mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(render["output"]["mp4Url"], stream=True, timeout=(15, 600)) as r:
        r.raise_for_status()
        with open(out, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    print("[%s] saved %s" % (name, out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--res", default="1920x1080")
    args = ap.parse_args()
    width, height = [int(x) for x in args.res.split("x")]
    size = {"width": width, "height": height}
    variations = json.loads((ROOT / "variations.json").read_text(encoding="utf8"))
    built = {}
    for name, v in variations.items():
        if args.only and name not in args.only:
            continue
        data = build(v)
        out = ROOT / "variations" / (name + ".json")
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(data), encoding="utf8")
        built[name] = data
        print("built", out)
    if args.no_render:
        return
    session.headers["Authorization"] = "Bearer " + KEY_FILE.read_text(encoding="utf8").strip()
    project_id = ensure_project()
    renders = {name: queue_variation(project_id, name, data, size) for name, data in built.items()}
    for name, render in renders.items():
        finish(name, render)


if __name__ == "__main__":
    main()
