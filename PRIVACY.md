# Privacy

Mateen is designed to work entirely on your own computer.

| Data | Where it goes | Kept? |
|---|---|---|
| Microphone audio | Streamed from the browser/app to the Mateen backend **on your computer or LAN**, recognised locally by the speech model | **Not stored** unless you enable *Keep recordings* (Settings). Then saved as WAV in `userdata/audio/`, deletable from the History screen. |
| Recognised words, results, mistakes, revision schedule | Local SQLite file `userdata/mateen.db` | Yes, until you delete them (History → delete, or delete `userdata/`). |
| Imported texts | `userdata/imports/` | Yes, until deleted. |
| Settings | Browser localStorage / app storage | Yes. |
| Access token | `userdata/access_token.txt` | Yes; delete the file to rotate it. |

* **No cloud services**: no audio or text is sent to any external API. There are no accounts,
  analytics, crash reporting or telemetry.
* **Network**: the only outbound connection is downloading the speech model from Hugging Face
  (once). Use `-Offline` afterwards to guarantee no network requests.
* **Browser microphone** is only active while you are reciting; the browser shows its indicator.
* The Android app talks only to the backend address you enter.
* When reporting bugs, do not attach recordings or `userdata/` unless you are comfortable
  sharing them publicly.
