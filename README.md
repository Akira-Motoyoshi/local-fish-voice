# Local Fish Voice

Apple Silicon Mac で Fish Audio S2 Pro の声の複製と読み上げをローカル実行するアプリです。参照音声の文字起こしにはローカルの Qwen3-ASR を使用します。Fish Audio の API キーや従量課金は不要です。

m4a（AAC）を含む WAV・MP3・FLAC などの参照音声をそのまま読み込めます（m4a は PyAV 経由でデコードします）。

Python 3.14 の仮想環境とモデル重みをこの Mac にセットアップ済みです。別の Mac で使う場合は、Python 3.13 以上で仮想環境を作り、`pip install -r requirements.txt` を実行してからモデルを取得してください。

## 起動

```sh
cd /Users/motoyoshiakira/local-fish-voice
sh start.sh
```

この Mac からは `http://127.0.0.1:8765`、同じ Wi-Fi に接続した iMac からはこの Mac の LAN IP アドレスにポート `8765` を付けて開きます。モデルはセットアップ時にダウンロード済みです。起動スクリプトは Hugging Face のオフラインモードを指定し、以後の音声処理で外部サービスを使いません。LAN 内の端末から画面にアクセスできるため、信頼できるネットワークで使用してください。

音声は一時ディレクトリに置き、アプリの終了時に削除します。生成した WAV はブラウザから保存できます。長い文章は短い区間に分けて生成します。内部の音声トークン数にはモデル上の上限がありますが、サービスの利用トークン・課金はありません。

Fish S2 Pro のモデル重みには [Fish Audio Research License](https://huggingface.co/fishaudio/s2-pro/blob/main/LICENSE.md) が適用されます。コードは [mlx-speech](https://github.com/appautomaton/mlx-speech) を利用します。

## ライセンス

このリポジトリのアプリコードは MIT License で提供します。Fish S2 Pro のモデル重みおよび派生物は別ライセンス（Fish Audio Research License）で、研究・非商用利用に限られます。商用利用には Fish Audio の書面による許諾が必要です。モデル重みはこのリポジトリに含めません。
