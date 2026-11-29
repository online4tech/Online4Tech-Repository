#!/usr/bin/env python3
"""Cloud-import ElieSat Extensions (GitLab) packages, scripts and artwork.

Packages (.ipk / .tar.gz) are uploaded as GitHub Release assets; only
metadata is kept in git. Install scripts (.sh) are copied as inert text
files into eliesat/scripts/ and are NEVER executed. The source repository
is never modified.
"""
from __future__ import annotations
import hashlib, json, os, re, shutil, subprocess, time
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[2]
SOURCE="https://gitlab.com/eliesat/extensions.git"
SOURCE_WEB="https://gitlab.com/eliesat/extensions"
TARGET=os.getenv("TARGET_REPO","online4tech/Online4Tech-Repository")
TOKEN=os.environ["GITHUB_TOKEN"]
API="https://api.github.com"
SESSION=requests.Session()
SESSION.headers.update({"Authorization":f"Bearer {TOKEN}","Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
WORK=Path(os.getenv("RUNNER_TEMP","/tmp"))/"o4t-eliesat-import"
SRC=WORK/"source"
IMAGE_EXT={".png",".jpg",".jpeg",".webp",".gif",".svg"}
PACKAGE_EXT={".ipk",".tar.gz"}
VERSION="eliesat-import-2026-11-29"
RELEASE_DATE="20261129"

# Top-level folder -> category (from the eliesat/extensions audit).
# Any folder not listed here falls back to "other".
CATEGORY_FOLDERS={
    "panels":["ajpanel","eliesatpanel","canpanel","emilpanel","epanel","linuxsat-panel","magicpanel","panelaio","pluginspanel","satvenuspanel","simple-zoom-panel","smartaddonspanel","ciefpsettingspanel","levi45-addon-manager","oneupdater","s4aupdater","opkg-tools"],
    "iptv":["bouquetmakerxtream","e2iplayer","e2iplayer-oem","e2m3u2bouquet","estalker","estalkerwebcontrol","feedcatcher","feedsfinder","filmxy","imdb","ip2sat","ipaudiopro","ipstreamer","iptosat","iptvarchive","iptvdream-all","jediepgxtream","jedimakerxtream","levi45iptv","m3uconverter","moviebrowser","moviesmanager","multistalker","multistalker-pro","mutiiptvadder","plutotv","rakutentv","samsungtvplus","stalkerportalconverter","suptv","tmdb","tvaddon","tvgarden","tvmanager","vavoo","vavoo-maker","whattowatch","xcplugin-forever","xklass","xstreamity","youtube","zoom","zoom-final-fix7x","zouplayer"],
    "settings":["isetting-e2","vhannibal-settings-motor","ciefpsettings","e2Bisskeyseditor","keyadder","dcw-key-add","bissfeedautokey","furybiss","lamedbmerger","levi45settings","chlogochanger","ts-sateditor","xmlupdatebyiet5","servicescanupdates","muticamadder"],
    "softcam":["oscam-status","ncam-status","mycam","emuinstaller","levi45emulator","alternativesoftcammanager","cccaminfo","easy-cccam","freeserver","levi45-freeserver","pulsesoftcamupdater"],
    "epg":["epgimport","epgimport-iet5","epgimport-mod-dorik1972","epggrabber","epggrabber2","epgtranslator"],
    "backup":["backupsuite","backupflashe","barryallen","meoboot","neoboot","openmultiboot","multibootselector","multiboot-flashonline","image-downloader"],
    "picons":["chocholousek-picons","mmpicons","missingpicons","picon-buddy","piconinstaller","setpicon","spinnerselector","advancedbootlogo","bootlogokids","bootlogoswapper","egamiboot","nfr4xboot","opdboot","skine2sentials","pluginskinmover"],
    "weather":["oaweather","oaweatheriet5","theweather","visualweather","weathermsn","weatherplugin","weatherplugin-icons","foreca","weathercomponenthandler"],
    "quran":["iqraaquran","quran","quran-karim","athantimes","athkar","azkar-almuslim","mawaqit"],
    "sports":["footonsat","footscores","livematch","simplysports","bundesliga-permanent-clock"],
    "radio":["hdfradio","radiom","radiogit","radiorelay","orangeaudio","mixaudio","audiomerge"],
    "system":["filecommander","dreamexplorer","crashlogviewer","hardwareinfo","diskcputemp","cacheflush","crondmanager","scriptexecuter","transmission","wireguard-vpn","surfsharkvpn","wifimanager","internetspeedtest","ipchecker","bitrate","boxtools","buttonpatcher","geminipatcher","multiquickbutton","newvirtualkeyboard","cutsclear","historyzapselector","screengrabber","screennames","screenrecorder","shootyourscreen","showclock","newpermanentclock","planerfs"],
}
CATEGORIES={folder:category for category,folders in CATEGORY_FOLDERS.items() for folder in folders}
CATEGORY_TITLES={"panels":"Panels","iptv":"IPTV","settings":"Settings","softcam":"Softcam","epg":"EPG","backup":"Backup","picons":"Picons","weather":"Weather","quran":"Quran","sports":"Sports","radio":"Radio","system":"System","other":"Other"}

def api(method,url,**kwargs):
    if not url.startswith("http"): url=API+url
    for attempt in range(5):
        r=SESSION.request(method,url,timeout=(30,300),**kwargs)
        if r.status_code in (200,201,202,204): return r
        if r.status_code in (429,500,502,503,504) and attempt<4:
            time.sleep(8*(attempt+1)); continue
        raise RuntimeError(f"GitHub API {method} {r.status_code}: {r.text[:600]}")
    raise RuntimeError("GitHub API retry limit")

def slug(value):
    value=value.lower().strip()
    value=re.sub(r"\.(ipk|deb)$","",value)
    value=re.sub(r"^enigma2-plugin-(extensions-|skins-)?","",value)
    value=re.sub(r"^skins?-","",value)
    value=re.sub(r"[_+].*$","",value)
    return re.sub(r"[^a-z0-9]+","-",value).strip("-") or "unnamed-addon"

def title(value):
    return re.sub(r"\s+"," ",value.replace("-"," ").replace("_"," ")).strip().title()

def clone_source():
    WORK.mkdir(parents=True,exist_ok=True)
    if SRC.exists(): shutil.rmtree(SRC)
    subprocess.run(["git","clone","--depth","1",SOURCE,str(SRC)],check=True)
    return subprocess.check_output(["git","-C",str(SRC),"rev-parse","HEAD"],text=True).strip()

def is_source_file(path):
    return ".git" not in path.relative_to(SRC).parts

def package_group(path):
    parts=path.relative_to(SRC).parts
    if len(parts)>=2:
        folder=parts[0]
    else:
        folder=re.sub(r"\.(ipk|tar\.gz)$","",path.name)
    category=CATEGORIES.get(folder,"other")
    addon_id="eliesat-"+slug(folder)
    return category,addon_id

def get_release(tag,name,body):
    try: return api("GET",f"/repos/{TARGET}/releases/tags/{tag}").json()
    except RuntimeError as e:
        if " 404:" not in str(e): raise
    return api("POST",f"/repos/{TARGET}/releases",json={"tag_name":tag,"target_commitish":"main","name":name,"body":body,"draft":False,"prerelease":False}).json()

def list_assets(release):
    found={}; page=1
    while True:
        batch=api("GET",f"/repos/{TARGET}/releases/{release['id']}/assets?per_page=100&page={page}").json()
        for a in batch: found[a["name"]]=a
        if len(batch)<100: break
        page+=1
    return found

def upload_asset(release,src,name,existing):
    h=hashlib.sha256(); size=src.stat().st_size
    with src.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    sha=h.hexdigest()
    if name in existing:
        old=existing[name]
        if int(old.get("size",-1))!=size: raise RuntimeError(f"Existing asset size conflict: {name}")
        old_sha=(old.get("digest") or "").lower().removeprefix("sha256:")
        if old_sha and old_sha!=sha: raise RuntimeError(f"Existing asset SHA conflict: {name}")
        return old,sha,size
    url=release["upload_url"].split("{",1)[0]
    headers={"Authorization":f"Bearer {TOKEN}","Accept":"application/vnd.github+json","Content-Type":"application/octet-stream"}
    with src.open("rb") as f: r=requests.post(url,params={"name":name},headers=headers,data=f,timeout=(30,900))
    if r.status_code!=201: raise RuntimeError(f"Upload failed {name}: {r.status_code} {r.text[:400]}")
    asset=r.json()
    if int(asset.get("size",-1))!=size: raise RuntimeError(f"Uploaded size mismatch: {name}")
    got=(asset.get("digest") or "").lower().removeprefix("sha256:")
    if got and got!=sha: raise RuntimeError(f"Uploaded SHA mismatch: {name}")
    existing[name]=asset
    return asset,sha,size

def copy_scripts():
    # Inert copy only: scripts are stored as plain text and NEVER executed.
    # Keep the path below the top-level folder, so versioned copies such as
    # ipaudiopro/1.2/ipaudiopro.sh and ipaudiopro/1.5/ipaudiopro.sh land in
    # different files instead of colliding on one name.
    copied=[]
    for p in sorted(SRC.rglob("*.sh")):
        if not p.is_file() or not is_source_file(p): continue
        rel=p.relative_to(SRC)
        parts=rel.parts
        folder=parts[0] if len(parts)>=2 else "root"
        subpath=rel.relative_to(folder) if len(parts)>=2 else rel
        dest=ROOT/"eliesat"/"scripts"/folder/subpath
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists():
            if hashlib.sha256(dest.read_bytes()).digest()!=hashlib.sha256(p.read_bytes()).digest():
                raise RuntimeError(f"Refusing to overwrite existing script: {dest.relative_to(ROOT)}")
            continue
        shutil.copy2(p,dest)
        copied.append({"addon_id":"eliesat-"+slug(folder),"source_path":rel.as_posix(),"target_path":dest.relative_to(ROOT).as_posix(),"size_bytes":p.stat().st_size})
    return copied

def copy_artwork():
    copied=[]
    for folder_dir in sorted([d for d in SRC.iterdir() if d.is_dir() and d.name!=".git"]):
        addon_id="eliesat-"+slug(folder_dir.name)
        for p in sorted(folder_dir.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXT or p.stat().st_size<=200: continue
            dest=ROOT/"assets"/"plugins"/addon_id/p.relative_to(folder_dir)
            dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.exists():
                if hashlib.sha256(dest.read_bytes()).digest()!=hashlib.sha256(p.read_bytes()).digest():
                    raise RuntimeError(f"Refusing to overwrite existing artwork: {dest.relative_to(ROOT)}")
                continue
            shutil.copy2(p,dest)
            copied.append({"kind":"plugin","addon_id":addon_id,"source_path":p.relative_to(SRC).as_posix(),"target_path":dest.relative_to(ROOT).as_posix(),"size_bytes":p.stat().st_size})
    return copied

def version_key(filename):
    match=re.search(r"(\d+(?:\.\d+)+)",filename)
    if not match: return (0,)
    return tuple(int(part) for part in match.group(1).split("."))

def choose_package(variants,addon_id):
    if addon_id=="eliesat-ajpanel":
        return max(variants,key=lambda x:(version_key(x["original_filename"]),x["original_filename"].lower()))
    return sorted(variants,key=lambda x:(("openatv" in x["original_filename"].lower()),x["original_filename"].lower()))[-1]

def main():
    source_commit=clone_source()
    packages=sorted([p for p in SRC.rglob("*") if p.is_file() and is_source_file(p) and (p.suffix.lower() in PACKAGE_EXT or p.name.lower().endswith(".tar.gz"))])
    if not packages: raise RuntimeError("No ElieSat packages found.")
    scripts=copy_scripts()
    images=copy_artwork()
    categories=sorted({package_group(p)[0] for p in packages})
    releases={}; existing={}
    for category in categories:
        tag=f"eliesat-extensions-{category}-library-{RELEASE_DATE}"
        releases[category]=get_release(tag,f"ElieSat Extensions {CATEGORY_TITLES[category]} Library",
          f"ElieSat Extensions {CATEGORY_TITLES[category]} packages imported from {SOURCE_WEB} at {source_commit}. Original package bytes and filenames are preserved. Source repository is unchanged.")
        existing[category]=list_assets(releases[category])
    groups={}; package_rows=[]
    for p in packages:
        category,addon_id=package_group(p)
        relpath=p.relative_to(SRC).as_posix()
        asset_name=f"{addon_id}--{re.sub(r'[^A-Za-z0-9._-]+','-',relpath.replace('/','__'))}"
        asset,sha,size=upload_asset(releases[category],p,asset_name,existing[category])
        row={"kind":"plugin","category":category,"addon_id":addon_id,"source_path":relpath,"original_filename":p.name,"asset_name":asset_name,
             "size_bytes":size,"sha256":sha,"download_url":asset["browser_download_url"]}
        package_rows.append(row); groups.setdefault(addon_id,[]).append(row)
        print(f"UPLOADED {category}/{addon_id}: {p.name} ({size:,} bytes)",flush=True)
    for addon_id,variants in sorted(groups.items()):
        folder=ROOT/"plugins"/addon_id
        folder.mkdir(parents=True,exist_ok=True)
        image_root=ROOT/"assets"/"plugins"/addon_id
        imgs=sorted([p for p in image_root.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXT]) if image_root.exists() else []
        icon=""
        for preferred in ("icon.png","logo.png","icon.webp","logo.webp","cover.png","cover.webp"):
            hit=next((p for p in imgs if p.name.lower()==preferred),None)
            if hit: icon=hit.relative_to(ROOT).as_posix(); break
        if not icon and imgs: icon=imgs[0].relative_to(ROOT).as_posix()
        shots=[p.relative_to(ROOT).as_posix() for p in imgs if p.relative_to(ROOT).as_posix()!=icon]
        chosen=choose_package(variants,addon_id)
        package_format="tar.gz" if chosen["original_filename"].lower().endswith(".tar.gz") else "ipk"
        metadata={"id":addon_id,"name":title(addon_id),"description":f"ملفات {title(addon_id)} المستوردة من مستودع ElieSat Extensions.",
          "version":VERSION,"status":"published","package_url":chosen["download_url"],"package_format":package_format,
          "icon":icon,"screenshots":shots,"supported_models":[],"compatibility_status":"unverified",
          "available_packages":[{"filename":x["original_filename"],"download_url":x["download_url"],"sha256":x["sha256"]} for x in variants],
          "source_repository":"eliesat/extensions","source_commit":source_commit}
        (folder/"addon.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        latest={"status":"published","version":metadata["version"],"package_format":package_format,"package_url":chosen["download_url"],
          "sha256":chosen["sha256"],"compatibility_status":"unverified","source_repository":"eliesat/extensions","source_commit":source_commit}
        (folder/"latest.json").write_text(json.dumps(latest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (folder/"SOURCE.md").write_text(
          f"# Source and provenance\n\n- Source repository: {SOURCE_WEB}\n- Source commit: {source_commit}\n- Original paths and SHA-256 values: catalog/eliesat-extensions-import.json\n- Package payloads are unchanged. Compatibility remains unverified until tested on a receiver.\n",
          encoding="utf-8")
    ipk_count=sum(1 for x in package_rows if x["original_filename"].lower().endswith(".ipk"))
    tarball_count=sum(1 for x in package_rows if x["original_filename"].lower().endswith(".tar.gz"))
    manifest={"schema_version":1,"generated_at":datetime.now(timezone.utc).isoformat(),"source_repository":"eliesat/extensions",
      "source_commit":source_commit,"source_modifications":"none","ipk_count":ipk_count,"tarball_count":tarball_count,
      "script_count":len(scripts),"image_count":len(images),
      "packages":package_rows,"images":images,"scripts":scripts,"release_urls":{k:v["html_url"] for k,v in releases.items()}}
    (ROOT/"catalog/eliesat-extensions-import.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"IMPORT COMPLETE: {ipk_count} IPKs, {tarball_count} tarballs, {len(scripts)} scripts, {len(images)} images, {len(groups)} catalog entries.",flush=True)

if __name__=="__main__": main()
