"""Register DeskMate native messaging for a selected installed browser."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from desktop_companion.config import data_directory

ROOT=Path(__file__).resolve().parent
HOSTS={
 "chrome":r"Software\Google\Chrome\NativeMessagingHosts\com.deskmate.browser",
 "edge":r"Software\Microsoft\Edge\NativeMessagingHosts\com.deskmate.browser",
 "opera":r"Software\Opera Software\NativeMessagingHosts\com.deskmate.browser",
 "firefox":r"Software\Mozilla\NativeMessagingHosts\com.deskmate.browser",
}


def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser",choices=HOSTS,required=True)
    parser.add_argument("--extension-id",help="Chromium extension ID shown at chrome://extensions")
    args=parser.parse_args()
    if args.browser != "firefox" and not args.extension_id:
        parser.error("--extension-id is required for Chromium browsers")
    if os.name != "nt":
        parser.error("This installer currently supports Windows only")
    import winreg
    host=ROOT/"dist"/"DeskMate"/"DeskMateBrowserHost.exe"
    if not host.exists():
        parser.error(f"Build DeskMate first; missing {host}")
    destination=data_directory()/"native-hosts"/f"{args.browser}.json"
    destination.parent.mkdir(parents=True,exist_ok=True)
    manifest={"name":"com.deskmate.browser","description":"DeskMate active tab bridge",
              "path":str(host),"type":"stdio"}
    if args.browser == "firefox":
        manifest["allowed_extensions"]=["activity@deskmate.local"]
    else:
        manifest["allowed_origins"]=[f"chrome-extension://{args.extension_id}/"]
    destination.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,HOSTS[args.browser]) as key:
        winreg.SetValueEx(key,"",0,winreg.REG_SZ,str(destination))
    print(f"Registered {args.browser} native host: {destination}")
    print(f"Extension folder: {ROOT/'browser_extension'/args.browser}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
