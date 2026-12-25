"""Run only on the disposable emulator created for this build."""
from pathlib import Path
import re, subprocess, time
from xml.etree import ElementTree as ET
root = Path("checks")
app = "com.kaskader.browser"
activity = app + "/com.kaskader.browser.MainActivity"

def adb(*args):
    return subprocess.check_output(["adb", *map(str,args)],timeout=25)

def launch():
    adb("shell","am","start","-W","-n",activity)
    time.sleep(1)

def snap(name):
    (root/(name+".png")).write_bytes(adb("exec-out","screencap","-p"))

def find(*names):
    for _ in range(4):
        raw=adb("exec-out","uiautomator","dump","/dev/tty").decode("utf8","replace")
        start=raw.find("<?xml")
        end=raw.find("</hierarchy>")
        if start>=0 and end>start:
            xml=raw[start:end+len("</hierarchy>")]
            (root/"latest.xml").write_text(xml)
            for node in ET.fromstring(xml).iter("node"):
                if node.get("package")!=app: continue
                text=node.get("text","")
                desc=node.get("content-desc","")
                if any(val in names or val.startswith(tuple(n+", " for n in names)) for val in [desc,text]):
                    x,y,r,b=map(int,re.findall(r"\d+",node.get("bounds")))
                    if r>x and b>y: return (int((x+r)/2),int((y+b)/2))
        time.sleep(.7)
    snap("failed")
    raise AssertionError(names)

def tap(*names):
    adb("shell","input","tap",*find(*names))
    time.sleep(.45)
    print("Tapped",names)

launch()
find("KASKADER")
tap("Aplicații Kaskader")
find("Kaskader ID")
find("Chat")
find("Market")
find("Marketplace")
snap("launcher")
adb("shell","input","keyevent","4")
find("KASKADER")
tap("Meniu")
find("Kaskader ID · Marcaje")
tap("Sincronizează marcajele")
find("Combină marcajele", "COMBINĂ MARCAJELE")
snap("sync")
tap("Anulează", "ANULEAZĂ")
find("KASKADER")
tap("Meniu")
tap("Marcaje")
find("Lista este goală.")
print("Local bookmarks unchanged after cancellation.")
