# Can Customize: rendering 3D product variations with the Blitframe API

[Blitframe](https://blitframe.com) is a cloud API and rendering engine that turns After Effects motion graphics into MP4, HLS, image frames and HTML5 ads. These are the files for the tutorial [Rendering 3D motion graphics with Blitframe](https://blitframe.com/blog/rendering-3d-motion-graphics-with-blitframe/).

This repository contains the After Effects export and the Python script from the Blitframe tutorial on rendering variations of 3D motion content. One After Effects 2027 composition with a 3D drink can is exported once, and three branded variations (`wild`, `juse`, `snc`) are rendered in the cloud by changing the brand texture, the can color, the backdrop gradient and the headline in `data.json`.

## Contents

| Path | What it is |
|---|---|
| `export/data.json` | The Blitframe export of the `Can Customize` composition (3840x2160, 25 fps, 125 frames) |
| `export/images/` | The template assets: `model_0.glb` (the can, with the droplet normal map), `img_0.png` (Drops Light), `img_1.png` (Drops Shade), `img_2.png` (default brand texture), and the three brand textures `brand_wild.png`, `brand_juse.png`, `brand_snc.png` |
| `variations.json` | The values for each variation |
| `make_variations.py` | Builds one data.json per variation, uploads the template, and renders the variations through the Blitframe API |
| `rendered_videos/` | The three variations rendered by the Blitframe API with this script (1920x1080, 25 fps, 5 s) |

## License

The script and the other files in this repository are under the [MIT](LICENSE) license. The 3D assets and images in `export/images/` are not: the asset license below applies to them.

## Asset license

All 3D assets and images in `export/images/` (the can model, the droplet textures and the brand textures) are the property of CodeArtworks Ltd. Commercial use of these assets is forbidden. They are included only for this tutorial and for experimental purposes.

The headline uses Barlow Condensed ExtraBold Italic (SIL Open Font License), which is available in the Blitframe font library, so no font file needs to be uploaded.

## Quick start

Requires Python 3 and `requests`:

```
pip install requests
```

Save your [Blitframe API key](https://app.blitframe.com/blitframe/api-keys) to `~/.blitframe/api_key.txt`, then run:

```
python make_variations.py
python make_variations.py --only juse
python make_variations.py --res 3840x2160
python make_variations.py --no-render
```

| Option | Effect |
|---|---|
| `--only <names>` | Render only the listed variations |
| `--res WxH` | Output size, default `1920x1080` |
| `--no-render` | Only write the variation data.json files to `variations/`, with no API calls |

The first run creates the cloud project, uploads `export/images/` and the base data.json, and stores the project ID in `cloud_project.json`. Later runs reuse that project and send only the data.json of each variation. Delete `cloud_project.json` to start over with a new project. Videos are saved to `videos/cloud/`.

## The After Effects setup

The demo consists of a single composition: 3840x2160, 25 fps, 5 seconds, using the Advanced 3D renderer. It contains a static camera, one can, a backdrop, and a headline. The can is an imported GLB model animated with two keyframes on its Position and Y Rotation, featuring a fast start and a long ease-out. A full-frame white solid set to Screen mode adds a few brief light flashes at the start.

The can's brand label is driven by an After Effects 2027 material override. The label material of the GLB is overridden by a 2D precomp, `CanMaterial_Custom`, which sits hidden in the same composition.

The material override applied to the can surface is a precomp built from four layers, from bottom to top: `Base Color`, a solid whose Fill effect sets the can color; `Brand Logo`, the brand artwork set to Screen mode; and `Drops Shade` and `Drops Light`, two condensation layers set to Multiply and Screen mode. The droplets also use a normal map baked into the GLB to catch highlights as the can turns. Because neither After Effects nor Blitframe refracts light through the drops, the water appearance is painted directly into those two condensation layers.

The brand assets are plain 4096x4096 PNG textures featuring white artwork on an opaque black background: `brand_wild.png`, `brand_juse.png`, and `brand_snc.png`. Because the Brand Logo layer is set to Screen mode, black lets the base color show through while white renders as solid white, allowing each texture to work with any can color.

The backdrop is a single large 3D solid, `Wall`, using a radial Gradient Ramp that is brightest behind the can and fades to dark toward the edges. Behind the can sits a 3D precomp layer, `Headline`, with a Gaussian Blur applied; it contains a single text layer, also named `Headline`.

Everything a client can change through the API is addressed by layer name in the exported data.json:

| Layer | Value in `variations.json` | What changes |
|---|---|---|
| `Brand Logo` (in `CanMaterial_Custom`) | `brandImage` | The brand image |
| `Base Color` (in `CanMaterial_Custom`) | `canColor` | The Fill color (`ADBE Fill-0002`), which is the can color |
| `Wall` | `bgCenterColor`, `bgEdgeColor` | The Gradient Ramp start and end colors (`ADBE Ramp-0002`, `ADBE Ramp-0004`), which set the background |
| `Headline` (in `Headline Text`) | `bgText`, `bgTextColor` | The text and its fill color |

Colors in `variations.json` are 0-255 RGB; the script converts them to 0-1.

## Rendering the variations with the Blitframe API

We export this composition from After Effects using the Blitframe exporter. Everything after the export runs through the Blitframe REST API: we upload the template once, send one data.json per brand, and render each variation in the cloud. The Python script below handles the API calls.

Because the API renders whatever data.json it receives, each variation is simply a data.json file containing that brand's image, colors, and headline. The API also supports a replacements feature, which swaps a layer's text, font, or image by its ID without resending the full data.json. While replacements would handle the brand image and headline, they do not cover effect values like the can color or backdrop gradient, so each variation here sends a modified data.json.

### Step 1: Get an API key

Create a key in the Blitframe console under API keys, if you have not done so already. Keep it out of your code and project folder: the script reads the key from a text file in your home directory and sends it as a Bearer token with each request.

```python
import json
from pathlib import Path

import requests

API = "https://api.blitframe.com/v1"
key = (Path.home() / ".blitframe" / "api_key.txt").read_text().strip()
session = requests.Session()
session.headers["Authorization"] = "Bearer " + key
```

### Step 2: Export your template

Export your composition using the Blitframe extension for After Effects. For this example, we export the Can Customize composition. The resulting export directory contains data.json alongside an images folder holding your assets, such as the 3D can model (model_0.glb) and default label textures. Copy any additional variation assets you plan to swap in, such as brand_wild.png, brand_juse.png, and brand_snc.png, into that same images folder so each variation can reference its texture by file name.

### Step 3: Upload your template and the brand images

Upload your binary assets using the uploads endpoint, which supports files up to 8 GB (within your plan's project size limit, with 3D models capped at 100 MB for .glb and 8 MB for .gltf): request an upload, PUT the file bytes to the returned signed URL, and mark the upload complete. Because the signed URL does not require an API key, send the PUT request using standard requests rather than your authenticated session.

```python
def upload(path):
    up = session.post(f"{API}/uploads", json={
        "fileName": path.name, "sizeBytes": path.stat().st_size,
    }).json()

    with open(path, "rb") as f:
        requests.put(up["url"], data=f).raise_for_status()

    session.post(f"{API}/uploads/{up['id']}/complete", headers={"Prefer": "wait=30"})
    return up["id"]
```

Next, create the project and save its initial version with all uploaded files. This initial data.json becomes the base of the project's main variation, and the API response confirms whether the version is ready to render.

```python
project = session.post(f"{API}/projects", json={"name": "Can Customize"}).json()

files = [{"path": "images/" + f.name, "uploadId": upload(f)}
         for f in sorted(Path("export/images").iterdir())]
files.append({"path": "data.json", "content": Path("export/data.json").read_text()})

version = session.post(f"{API}/projects/{project['id']}/versions", json={
    "message": "Template and brand images", "files": files,
}).json()

if not version["renderable"]:
    raise RuntimeError("; ".join(version["problems"]))
```

To avoid re-uploading static assets on future runs, store the returned project ID locally (for example, in cloud_project.json). Once the project is initialized, subsequent variation runs only need to send updated data.json payloads.

### Step 4: Define your variations

Define each variant as an entry in a configuration file (such as variations.json). For this example, each brand entry specifies its brand texture file, the can color, the two backdrop gradient colors, and the headline text along with its color.

```json
"wild": {
    "brandImage": "brand_wild.png",
    "canColor": [214, 10, 10],
    "bgCenterColor": [150, 26, 50],
    "bgEdgeColor": [46, 8, 18],
    "bgText": "WILD",
    "bgTextColor": [215, 60, 88]
}
```

### Step 5: Build one data.json per variation

For each variant entry, load your exported data.json and update the target layers by name. Helper functions like layer() and asset() locate layers or precomps using their nm (name) property, while effect properties are targeted by their After Effects match names. For example, ADBE Fill-0002 sets the Fill color, and ADBE Ramp-0002 and ADBE Ramp-0004 control the Gradient Ramp start and end colors.

```python
data = json.loads(Path("export/data.json").read_text())

material = asset(data, "CanMaterial_Custom")
brand = layer(material["layers"], "Brand Logo")
image = next(a for a in data["assets"] if a["id"] == brand["refId"])
image["p"] = v["brandImage"]
set_effect_color(layer(material["layers"], "Base Color"), "ADBE Fill-0002", v["canColor"])

wall = layer(data["layers"], "Wall")
set_effect_color(wall, "ADBE Ramp-0002", v["bgCenterColor"])
set_effect_color(wall, "ADBE Ramp-0004", v["bgEdgeColor"])

text = layer(asset(data, "Headline Text")["layers"], "Headline")["t"]["d"]["k"][0]["s"]
text["t"] = v["bgText"]
text["fc"] = [c / 255 for c in v["bgTextColor"]]
```

### Step 6: Set the output size

Although the template composition is 3840x2160, you do not need to modify the project to export at a lower resolution. The POST /v1/renders endpoint accepts a size parameter (width and height). The composition renders at its native resolution and scales to fit the target dimensions, adding black margins (letterboxing or pillarboxing) if the aspect ratio differs. Define this once and pass it with each render request in Step 8:

```python
size = {"width": 1920, "height": 1080}
```

### Step 7: Save each data.json as a variation

Create a separate variation for each brand from main, then submit its modified data.json as an edit to save a new version and set it as that variation's head. Because the images and 3D model are already uploaded to the project, the edit payload only needs to include data.json:

```python
session.post(f"{API}/projects/{project_id}/variations",
             json={"name": name, "fromVariation": "main"})

version = session.post(f"{API}/projects/{project_id}/versions", json={
    "variation": name,
    "message": f"{name}: brand image, colours and headline",
    "files": [{"path": "data.json", "content": json.dumps(data)}],
}).json()
```

If you re-run the workflow later with updated values, you can push a new version directly to the existing variation. In the Blitframe console, the project lists wild, juse, and snc alongside main, each maintaining its own version history.

### Step 8: Queue the renders

Send one render request per variation, targeting its specific versionId. Queue all variations before waiting for their completion so they render in parallel:

```python
render = session.post(f"{API}/renders", json={
    "versionId": version["id"], "format": "mp4", "quality": "high", "name": name,
    "size": size,
}).json()
```

### Step 9: Wait for completion and download the videos

Include the Prefer: wait=50 header when polling a render's status. The API holds the connection open until the render completes or 50 seconds elapse, avoiding tight polling loops. Once the render succeeds, download the output from mp4Url (a signed URL valid for one hour that requires no API key):

```python
while render["status"] in ("queued", "rendering"):
    render = session.get(f"{API}/renders/{render['id']}",
                         headers={"Prefer": "wait=50"}).json()

if render["status"] != "succeeded":
    raise RuntimeError(render["error"])

video = requests.get(render["output"]["mp4Url"])
Path(f"videos/cloud/{name}.mp4").write_bytes(video.content)
```

This produces three 1920x1080, 25 fps, five-second MP4 videos in videos/cloud, one for each brand. To generate additional variants, add new entries to variations.json and run the script again.
