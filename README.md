# Köksradion – Bose SoundTouch spelar Sveriges Radio igen

Bose har stängt radiotjänsten (TuneIn) i SoundTouch-högtalarna, så knapparna 1–6 slutade fungera.
Det här programmet gör att de fungerar igen, **utan ny hårdvara och utan skärm**:

1. Någon trycker på t.ex. knapp 1 på högtalaren.
2. Högtalaren meddelar det på hemnätet. Programmet, som körs i bakgrunden på en dator som alltid står på, hör det.
3. Programmet hämtar kanalen från Sveriges Radio och skickar den till högtalaren med **AirPlay**.
   Ljudet går direkt över nätet. **Datorns eget ljud används inte och påverkas inte.**

Av-knappen och volymknapparna på högtalaren fungerar som vanligt. Man kan också spela från mobilen med
AirPlay som vanligt: då backar radion och låter mobilen spela. Ett tryck på en knapp startar radion igen. Trycker man på en knapp när
högtalaren är avstängd, vaknar den och spelar. Det tar ca 4 sekunder från tryck till ljud.

Testat med Bose SoundTouch 10 (firmware 27.0.6). Bör fungera med andra SoundTouch-modeller som har AirPlay.

## Installera

> Enklast: klistra in [INSTRUKTION-FOR-CLAUDE.md](INSTRUKTION-FOR-CLAUDE.md) i Claude på datorn som ska köra programmet.

Förberedelse: installera **Python** från https://www.python.org/downloads/
(Windows: kryssa i *"Add python.exe to PATH"*). Ladda ner programmet (grön knapp *Code → Download ZIP*) och packa upp.

**Mac**: lägg mappen i t.ex. `~/Koksradion` och dubbelklicka på `installera-mac.command`
(eller kör `bash installera-mac.command` i Terminalen). Svara *Tillåt* om Macen frågar om lokalt nätverk.
Radion startar sedan av sig själv när Macen startar och någon är inloggad.

**Windows**: lägg mappen i t.ex. `C:\Koksradion`, högerklicka på `1-installera.bat` → *Kör som administratör*.
Radion startar sedan av sig själv när datorn startar, även om ingen är inloggad.

**Datorn får inte gå i viloläge.** Stäng av automatisk vila (vid nätadapter).

## Första start

Programmet ställer in sig självt:
- Det letar upp Bose-högtalaren på nätet. Finns flera: välj på inställningssidan.
- Det läser vilka kanaler som redan ligger sparade på högtalarens knappar (t.ex. "P4 Västerbotten")
  och ger knapparna samma kanaler.

## Inställningssidan

`http://localhost:8742` på datorn som kör programmet, eller `http://<datorns-namn>:8742` från en mobil på samma nät.
Där väljer man högtalare, vad knapp 1–6 spelar (alla Sveriges Radios kanaler), volym och stopp.

## Filer

| Fil | Vad |
|---|---|
| `bose_radio.py` | Själva programmet |
| `installningar.html` | Inställningssidan |
| `config.json` | Skapas vid första start: vald högtalare och knappval |
| `bose-radio.log` | Logg: knapptryck, vad som spelas, fel |
| `installera-mac.command` / `avinstallera-mac.command` | Installation för Mac |
| `1-installera.bat` / `2-testa-synligt.bat` / `3-avinstallera.bat` | Installation och felsökning för Windows |

## Tekniska detaljer

- Högtalarens lokala API: port 8090 (volym, presets m.m.). Knapptryck kommer som händelser på websocket port 8080
  (`nowSelectionUpdated` med preset-id).
- AirPlay skickas med [pyatv](https://pyatv.dev) (låst till 0.18.0). Två saker måste vara avstängda för att det ska fungera:
  - **metadata** (låttext). Högtalaren lägger på när den tar emot den.
  - pyatvs inläsning av låtinfo ur strömmen. Den väntar ~10 s på en radioström som aldrig tar slut.
- Högtalaren hittas på sitt fasta id (MAC), inte på sin adress, som kan ändras. Senaste adressen sparas för snabb start.
- Strömmar bryts och återansluts automatiskt. Väljer någon Bluetooth/AUX eller stänger av högtalaren, slutar programmet skicka.
- **Spotify:** högtalaren har Spotify Connect. Välj högtalaren direkt i Spotify-appen.
