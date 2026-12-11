# Mars Camera Python Bridge

iCentral付属のIMV Python SDKを使い、PLCトリガーでカメラから届く画像を受け取ります。Flutterを起動しないPython単独保存と、Flutter向けTCP配信を設定で切り替えられます。

## Pythonだけで画像を保存

`bridge_config.json` の初期設定はPython単独保存です。

この設定ファイルには英語の `//` または `/* ... */` コメントを記入できます。Python Bridgeはコメントを取り除いて読み込むため、通常のJSONよりコメントを含むJSONC形式として扱います。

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

保存先は初期設定で `captures` です。PowerShellでプロジェクトフォルダーから起動します。

```powershell
python .\mars_camera_bridge.py
```

PLCトリガーで受信するたびに画像を保存します。ファイル名は次の形式です。

```text
cam01_20261210_174217_123_frame0000000042.png
```

カメラ一覧を確認する場合:

```powershell
python .\mars_camera_bridge.py --list
```

`camera_indices: "all"` ではSDKが検出したすべてのカメラを使います。特定のカメラだけ使う場合は `"camera_indices": [0, 1]` のように一覧のindexを指定します。各カメラの保存画像は `cam01_...`、`cam02_...` のように分かれます。

## 画像形式

- `png`: 標準Pythonだけで保存できます。可逆圧縮です。
- `bmp`: 標準Pythonだけで保存できます。ファイルサイズが大きくなります。
- `jpg` / `jpeg`: Pillowが必要です。必要な場合だけ `python -m pip install Pillow` を実行します。JPEGは非可逆圧縮です。

## Flutter連携

`bridge_config.json` の `mode` を次のいずれかにします。

| mode | 動作 |
|---|---|
| `save` | 画像をファイルへ保存。Flutter不要（初期設定） |
| `tcp` | `127.0.0.1:8765` でFlutterへ配信。画像ファイルは保存しない |
| `both` | 保存とFlutter配信を同時に行う |

コマンドラインからも上書きできます。

```powershell
python .\mars_camera_bridge.py --mode tcp
python .\mars_camera_bridge.py --mode both --save-directory D:\MarsImages --image-format bmp
python .\mars_camera_bridge.py --cameras 0,1
```

## 別PC用のBridge exeを作成

PyInstallerでPython BridgeをWindows用exeにし、iCentral SDKのPythonファイルとx64 Runtime DLLを同じ配布フォルダーへまとめます。ビルドPCには次の場所にiCentralがインストールされている必要があります。

```text
C:\Program Files\iCentral\iCentral
```

PowerShellでこのプロジェクトのフォルダーへ移動し、ビルドスクリプトを実行します。

```powershell
cd C:\Users\dhanu\Desktop\Sangiken\Mars_camera
python .\tools\build_bridge.py
```

スクリプトは `build\bridge_package_input` にBridgeのソース、`bridge_config.json`、iCentralのPython SDKとx64 RuntimeをコピーしてからPyInstallerを実行します。USBカメラドライバーのインストーラーも、出力フォルダー内の `Drivers\USBDriver` にコピーします。

完成物は次のフォルダーです。`MarsCameraBridge` フォルダー全体を別PCへコピーしてください。exe単体では動きません。

```text
dist\MarsCameraBridge\
├─ MarsCameraBridge.exe
├─ _internal\                 # Python、Bridge、iCentral SDK / Runtime
├─ bridge_config.json         # 外部設定ファイル
├─ Drivers\USBDriver\        # USBカメラドライバーのインストーラー
└─ logs\
```

ビルドPCでexeを確認する場合:

```powershell
cd C:\Users\dhanu\Desktop\Sangiken\Mars_camera\dist\MarsCameraBridge
.\MarsCameraBridge.exe
```

別PCでは、必要に応じて `Drivers\USBDriver\instUSBDriver.exe` を管理者として実行してUSBドライバーをインストールし、カメラを接続してからBridgeを起動します。ログは `logs\mars_camera_bridge.log`、設定はexeの横の `bridge_config.json` を使います。

`bridge_config.json` の `mode` が `tcp` のとき、配布用exeは自分のコンソール画面を隠し、ログはファイルに記録します。PythonスクリプトをPowerShellから直接起動した場合は、PowerShell画面を隠しません。

> iCentral SDK Runtime DLLとUSBドライバーはベンダー提供ファイルです。別PCへの再配布前に、iCentralのライセンス条件で再配布が許可されていることを確認してください。カメラドライバーはファイルをコピーするだけではインストールされません。

FlutterからBridgeを自動起動するには、別途Flutter側に子プロセス起動処理を追加します。このビルド手順だけではFlutter起動時のBridge自動起動は有効になりません。

## ログとトラブルシューティング

ログは `logs\mars_camera_bridge.log` に保存し、5 MBごとにローテーションして過去5ファイルを残します。起動、SDK/カメラ検出、保存数、接続、警告、エラーを記録します。全フレームをログ出力しないため、60 ms間隔でもログが急増しません。

詳しいログを出す場合:

```powershell
python .\mars_camera_bridge.py --log-level DEBUG
```

保存は4つのワーカーで並列処理し、PNGは圧縮レベル1で保存します（画質を変えない可逆PNGです）。`save_queue_size` は64枚に増やし、短い負荷の集中を吸収します。キューが満杯になった場合は、トリガー画像を黙って捨てないよう停止してエラーを記録します。`save_queue_size` を増やすと使用メモリも増えます。

撮像間隔が変わった場合は `expected_frame_interval_ms` を変更します。例えば20 ms間隔なら約50 fpsです。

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

`expected_frame_interval_ms` はログに出す想定間隔です。トリガー待ちの間にフレーム未受信 WARNING は出さず、カメラや接続、保存の問題だけを記録します。撮像ループに固定待ちは入れないため、SDKに届いた画像を取得します。20 msでは50枚/秒です。PNG圧縮を軽くし、4ワーカーと64枚のキューで短い負荷の集中に備えます。継続して保存速度を超える撮像では、さらに高速な保存先や形式の見直しが必要です。

## 複数カメラ

初期設定の `"camera_indices": "all"` では、SDKが列挙したすべてのカメラを開きます。特定のカメラだけ使う場合はindexの配列を設定します。

```json
"camera_indices": [0, 1]
```

`--list` の番号は0から始まります。保存時はカメラごとにファイル名の `cam01`、`cam02` が変わります。TCP配信では各JSONヘッダーに `camera_index` と `camera_number` が入るので、Flutter側でどのカメラの画像か判別できます。複数台を同時に使う場合はUSB帯域、PCの処理能力、保存先ディスクの速度が足りることを実機で確認してください。

## フォルダー構成

```text
Mars_camera/
├─ bridge_config.json          # 保存形式、出力先、運転モード
├─ mars_camera_bridge.py       # 起動ランチャー
├─ tools/
│  └─ build_bridge.py          # SDKを集めてPyInstallerで配布用Bridgeを作成
├─ mars_camera_bridge/
│  ├─ cli.py                   # 起動処理、JSON設定
│  ├─ config.py                # SDK場所と設定型
│  ├─ sdk.py                   # SDK読み込みとカメラ一覧
│  ├─ camera.py                # カメラ接続とフレーム取得
│  ├─ image_writer.py          # PNG/BMP/JPEG保存
│  ├─ frame_store.py           # 最新画像の保持
│  ├─ protocol.py              # TCP画像パケット
│  ├─ server.py                # Flutter接続待ち受け
│  └─ logging_setup.py         # ログ設定
├─ captures/                   # 保存画像
└─ logs/                       # ログファイル
```

Bridgeはカメラの `TriggerMode` / `TriggerSource` を変更しません。iCentralがカメラを使用中で開けない場合は、iCentral側のカメラ接続を終了してから起動してください。

現在の保存画像はカメラSDKからRGB8へ変換したものです。PNG/BMPはその8-bit RGB画像を保存します。元の高ビット深度データを保管したい場合は、別のRAW保存機能が必要です。実際の保存速度とフレーム欠落の有無は、カメラを検出できる状態で確認してください。
