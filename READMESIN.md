# Mars Camera Python Bridge

මෙම වැඩසටහන iCentral සමඟ එන IMV Python SDK භාවිතයෙන් PLC trigger එකක් ලැබුණු විට Mars USB කැමරාවෙන් රූප ලබාගනී. Flutter ක්‍රියාත්මක නොකර රූප ගොනු ලෙස සුරැකීමත්, Flutter වෙත TCP මඟින් යැවීමත් සැකසුම් මඟින් තෝරාගත හැක.

## Python මඟින් පමණක් රූප සුරැකීම

`bridge_config.json` හි ආරම්භක සැකසුම Python මඟින් පමණක් රූප සුරැකීමයි.

මෙම config ගොනුවේ English `//` හෝ `/* ... */` comments ලිවිය හැක. Python Bridge එක JSON කියවීමට පෙර comments ඉවත් කරන නිසා, මෙය comments සහිත JSONC ආකෘතියක් ලෙස භාවිත වේ.

```json
{
  "mode": "save",
  "camera_indices": "all",
  "save_directory": "captures",
  "image_format": "png",
  "jpeg_quality": 95,
  "save_queue_size": 64,
  "save_worker_count": 4,
  "expected_frame_interval_ms": 60
}
```

පෙරනිමි සුරැකුම් ස්ථානය `captures` වේ. PowerShell භාවිතයෙන් project ෆෝල්ඩරය තුළ සිට වැඩසටහන ආරම්භ කරන්න.

```powershell
python .\mars_camera_bridge.py
```

PLC trigger එකකින් රූපයක් ලැබෙන සෑම වාරයකම එය සුරැකේ. ගොනු නාමයේ කැමරා අංකය, දිනය, වේලාව සහ frame අංකය ඇතුළත් වේ.

```text
cam01_20261210_174217_123_frame0000000042.png
```

කැමරා ලැයිස්තුව බැලීමට:

```powershell
python .\mars_camera_bridge.py --list
```

`camera_indices: "all"` යන සැකසුමෙන් SDK හඳුනාගත් සියලුම කැමරා භාවිත කරයි. විශේෂිත කැමරා පමණක් භාවිත කිරීමට ලැයිස්තුවේ index අගයන් `"camera_indices": [0, 1]` ලෙස සකසන්න. සුරැකෙන ගොනු නාම `cam01_...`, `cam02_...` ලෙස කැමරාව අනුව වෙන් වේ.

## රූප ආකෘති

- `png`: අමතර Python පැකේජ අවශ්‍ය නොවේ. රූපයේ දත්ත අහිමි නොවන ලෙස සම්පීඩනය කරයි.
- `bmp`: අමතර Python පැකේජ අවශ්‍ය නොවේ. ගොනු ප්‍රමාණය විශාල වේ.
- `jpg` / `jpeg`: Pillow අවශ්‍ය වේ. අවශ්‍ය නම් පමණක් `python -m pip install Pillow` ක්‍රියාත්මක කරන්න. JPEG සම්පීඩනයේදී රූප දත්තවලින් කොටසක් අහිමි වේ.

## Flutter සමඟ සම්බන්ධ කිරීම

`bridge_config.json` හි `mode` අගය පහත එකක් ලෙස සකසන්න.

| mode | ක්‍රියාව |
|---|---|
| `save` | රූප ගොනු ලෙස සුරකියි. Flutter අවශ්‍ය නොවේ (පෙරනිමි සැකසුම) |
| `tcp` | `127.0.0.1:8765` හරහා Flutter වෙත රූප යවයි. රූප ගොනු ලෙස සුරැකෙන්නේ නැත |
| `both` | රූප සුරැකීමත් Flutter වෙත යැවීමත් එකවර කරයි |

Command line එකෙන්ද සැකසුම් වෙනස් කළ හැක.

```powershell
python .\mars_camera_bridge.py --mode tcp
python .\mars_camera_bridge.py --mode both --save-directory D:\MarsImages --image-format bmp
python .\mars_camera_bridge.py --cameras 0,1
```

## වෙනත් PC එකක් සඳහා Bridge exe සෑදීම

PyInstaller භාවිතයෙන් Python Bridge එක Windows exe එකක් කර, iCentral Python SDK ගොනු සහ x64 Runtime DLL එකම package folder එකට එකතු කළ හැක. Build කරන PC එකේ iCentral මෙම ස්ථානයේ install කර තිබිය යුතුය:

```text
C:\Program Files\iCentral\iCentral
```

PowerShell එකෙන් project folder එකට ගොස් build script එක ක්‍රියාත්මක කරන්න:

```powershell
cd C:\Users\dhanu\Desktop\Sangiken\Mars_camera
python .\tools\build_bridge.py
```

Script එක `build\bridge_package_input` තුළ Bridge source, `bridge_config.json`, iCentral Python SDK සහ x64 Runtime එක copy කර, ඉන්පසු PyInstaller ක්‍රියාත්මක කරයි. USB camera driver installer එකත් output folder එකේ `Drivers\USBDriver` තුළ copy කරයි.

Build එකෙන් පසු `dist\MarsCameraBridge` folder එක සම්පූර්ණයෙන්ම වෙනත් PC එකට copy කරන්න. exe එක පමණක් copy කිරීම ප්‍රමාණවත් නොවේ.

```text
dist\MarsCameraBridge\
├─ MarsCameraBridge.exe
├─ _internal\                 # Python, Bridge, iCentral SDK / Runtime
├─ bridge_config.json         # වෙනස් කළ හැකි settings
├─ Drivers\USBDriver\        # USB camera driver installer
└─ logs\
```

Build PC එකේ exe එක පරීක්ෂා කිරීම:

```powershell
cd C:\Users\dhanu\Desktop\Sangiken\Mars_camera\dist\MarsCameraBridge
.\MarsCameraBridge.exe
```

වෙනත් PC එකේ අවශ්‍ය නම් `Drivers\USBDriver\instUSBDriver.exe` administrator ලෙස run කර USB driver install කරන්න. ඉන්පසු camera එක සම්බන්ධ කර Bridge එක start කරන්න. Log ගොනුව `logs\mars_camera_bridge.log` වන අතර settings ගොනුව exe එක අසල ඇති `bridge_config.json` වේ.

> iCentral SDK Runtime DLL සහ USB driver යනු vendor ගොනු වේ. වෙනත් PC එකකට ලබාදීමට පෙර iCentral license එකෙන් නැවත බෙදාහැරීම අවසර දී ඇති බව තහවුරු කරන්න. Driver ගොනු copy කිරීමෙන් පමණක් driver එක install නොවේ.

Flutter ආරම්භ කරන විට Bridge එක ස්වයංක්‍රීයව start කිරීමට Flutter පැත්තේ process-start code එකත් එකතු කළ යුතුය. මෙහි build script එකෙන් පමණක් එම auto-start ක්‍රියාකාරී නොවේ.

TCP mode එකේ packaged exe එක තම console window එක සඟවා log ගොනුවට ලියයි. Python script එක PowerShell වෙතින් ධාවනය කරන විට එම terminal එක සඟවන්නේ නැත.

## Log සහ ගැටලු සොයා බැලීම

Log එක `logs\mars_camera_bridge.log` ගොනුවට ලියවේ. එය 5 MB වූ විට නව log ගොනුවක් ආරම්භ කර, පැරණි ගොනු 5ක් තබාගනී. ආරම්භය, SDK/කැමරා හඳුනාගැනීම, සුරැකි රූප ගණන, සම්බන්ධතා සහ දෝෂ එහි සටහන් වේ. Trigger නොපැමිණෙන කාලයට WARNING log එකක් නොලියයි; සෑම frame එකක්ම වෙන වෙනම log නොකරයි.

වඩාත් විස්තරාත්මක log එකක් ලබාගැනීමට:

```powershell
python .\mars_camera_bridge.py --log-level DEBUG
```

PNG සුරැකීම දැන් compression level 1 භාවිත කරයි; එය image quality වෙනස් නොකර CPU භාවිතය අඩු කරයි. Worker 4ක් එකවර save කරන අතර queue එක frames 64 දක්වා වැඩි කර ඇත. කෙටි load වැඩිවීම් මේවා මඟින් අඩු කිරීමට උදව් වේ. Queue එක නැවතත් පිරුණහොත් image අහිමි වීම නිහඬව සිදුවීම වැළැක්වීමට Bridge එක නවතී. Queue ධාරිතාව වැඩි කිරීමෙන් memory භාවිතයද වැඩි වේ.

## කැමරාවේ frame අතරමැදිය සැකසීම

කැමරාවේ trigger එකෙන් රූප පැමිණෙන අතරමැදිය වෙනස් වුවහොත් `expected_frame_interval_ms` අගය වෙනස් කරන්න. උදාහරණයක් ලෙස 20 ms යනු තත්පරයකට frames 50ක් පමණ වේ.

```json
{
  "mode": "save",
  "camera_indices": "all",
  "save_directory": "captures",
  "image_format": "png",
  "jpeg_quality": 95,
  "save_queue_size": 64,
  "save_worker_count": 4,
  "expected_frame_interval_ms": 20
}
```

`expected_frame_interval_ms` අගය log එකේ අපේක්ෂිත අතරමැදිය ලෙස පෙන්වයි. Trigger එනතුරු frame නොලැබෙන කාලය සඳහා WARNING log එකක් නොලියයි; කැමරා, සම්බන්ධතා හෝ image-save ගැටලු පමණක් log කරයි. වැඩසටහන තුළ ස්ථාවර ප්‍රමාදයක් යොදා නැති නිසා SDK වෙත ලැබෙන රූප පැමිණි විගස ලබාගනී. 20 ms අතරමැදියකදී තත්පරයකට රූප 50ක් පමණ ලැබේ. PNG compression සහ parallel writers වැඩිදියුණු කළாலும், දිගටම save වේගයට වඩා වේගයෙන් trigger ලැබුණහොත් output disk/format තවත් වේගවත් කළ යුතුය.

## කැමරා කිහිපයක් භාවිත කිරීම

පෙරනිමි `"camera_indices": "all"` සැකසුමෙන් SDK ලැයිස්තුවේ ඇති සියලුම කැමරා විවෘත වේ. තෝරාගත් කැමරා පමණක් භාවිත කිරීමට index ලැයිස්තුවක් යොදන්න.

```json
"camera_indices": [0, 1]
```

`--list` හි කැමරා index අංක 0 සිට ආරම්භ වේ. ගොනු ලෙස සුරැකීමේදී නාමයේ `cam01`, `cam02` ආදියෙන් කැමරාව හඳුනාගත හැක. TCP දත්තවල JSON header එකට `camera_index` සහ `camera_number` ඇතුළත් වේ; එමඟින් Flutter හට රූපය පැමිණි කැමරාව හඳුනාගත හැක. කැමරා කිහිපයක් එකවර භාවිත කරන විට USB bandwidth, පරිගණකයේ ක්‍රියාකාරීත්වය සහ disk ලිවීමේ වේගය ප්‍රමාණවත්දැයි පරීක්ෂා කරන්න.

## ෆෝල්ඩර ව්‍යුහය

```text
Mars_camera/
├─ bridge_config.json          # සුරැකුම් ආකෘතිය, ස්ථානය සහ ක්‍රියාකාරී මාදිලිය
├─ mars_camera_bridge.py       # වැඩසටහන ආරම්භ කරන ගොනුව
├─ tools/
│  └─ build_bridge.py          # SDK එක එකතු කර PyInstaller package එක සාදයි
├─ mars_camera_bridge/
│  ├─ cli.py                   # ආරම්භක සැකසුම් සහ JSON කියවීම
│  ├─ config.py                # SDK ස්ථානය සහ සැකසුම් වර්ග
│  ├─ sdk.py                   # SDK කියවීම සහ කැමරා ලැයිස්තුව
│  ├─ camera.py                # කැමරා සම්බන්ධතාව සහ frame ලබාගැනීම
│  ├─ image_writer.py          # PNG/BMP/JPEG ලෙස සුරැකීම
│  ├─ frame_store.py           # නවතම රූපය තබාගැනීම
│  ├─ protocol.py              # TCP රූප දත්ත ආකෘතිය
│  ├─ server.py                # Flutter සම්බන්ධතාව බලාසිටීම
│  └─ logging_setup.py         # Log සැකසුම්
├─ captures/                   # සුරැකි රූප
└─ logs/                       # Log ගොනු
```

Bridge එක කැමරාවේ `TriggerMode` / `TriggerSource` සැකසුම් වෙනස් නොකරයි. iCentral කැමරාව භාවිත කරමින් සිටින නිසා Bridge එකට කැමරාව විවෘත කළ නොහැකි නම්, iCentral හි කැමරා සම්බන්ධතාව නවතා පසුව Bridge එක ආරම්භ කරන්න.

දැනට සුරැකෙන රූප කැමරා SDK මඟින් RGB8 ආකෘතියට පරිවර්තනය කළ රූප වේ. PNG/BMP මඟින් එම 8-bit RGB රූපය සුරැකේ. කැමරාවේ මුල් high-bit-depth දත්ත අවශ්‍ය නම්, වෙනම RAW සුරැකුම් පහසුකමක් අවශ්‍ය වේ. සත්‍ය සුරැකුම් වේගය සහ frame අහිමිවීම් තිබේද යන්න කැමරාව හඳුනාගත් පසු පරීක්ෂා කරන්න.
