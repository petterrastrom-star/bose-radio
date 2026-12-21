"""Bose-radio: högtalarens knappar 1-6 spelar Sveriges Radio via AirPlay.

Programmet:
  1. letar upp Bose-högtalaren på hemnätet (via dess fasta MAC-adress),
  2. lyssnar på högtalaren och märker när någon trycker på knapp 1-6,
  3. hämtar rätt kanal från Sveriges Radio och skickar den till högtalaren
     med AirPlay. Datorns eget ljud används inte.
  4. visar en enkel inställningssida på http://<datorn>:8742

Starta:  python bose_radio.py
"""

import asyncio
import json
import logging
import logging.handlers
import re
import sys
import time
from pathlib import Path
from typing import Optional

import aiohttp
from aiohttp import web
import pyatv
import pyatv.exceptions
from pyatv.const import Protocol
from pyatv.interface import MediaMetadata
from pyatv.protocols.raop import audio_source as _pyatv_audio_source
from pyatv.support.metadata import EMPTY_METADATA

HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "config.json"
LOG_FILE = HERE / "bose-radio.log"
SR_API = "https://api.sr.se/api/v2/channels?format=json&pagination=false"

log = logging.getLogger("bose-radio")


# pyatv försöker läsa "låtinfo" ur strömmen innan den spelar. På en radioström
# som aldrig tar slut väntar den då ~10 sekunder i onödan. Hoppa över det.
async def _no_metadata(_buffer):
    return EMPTY_METADATA


_pyatv_audio_source.get_buffered_io_metadata = _no_metadata


# --------------------------------------------------------------------------
# Inställningar
# --------------------------------------------------------------------------
def load_config() -> dict:
    if not CONFIG_FILE.exists():  # första start: utgå från exemplet
        save_config(json.loads((HERE / "config.example.json").read_text(encoding="utf-8")))
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_config(cfg: dict) -> None:
    tmp = CONFIG_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    tmp.replace(CONFIG_FILE)


# --------------------------------------------------------------------------
# Sveriges Radio
# --------------------------------------------------------------------------
class SverigesRadio:
    def __init__(self, http: aiohttp.ClientSession):
        self.http = http
        self.channels = {}  # id -> {"namn":..., "url":...}
        self.fetched_at = 0.0

    async def refresh(self, force: bool = False) -> None:
        if not force and self.channels and time.time() - self.fetched_at < 6 * 3600:
            return
        try:
            async with self.http.get(SR_API, timeout=aiohttp.ClientTimeout(total=15)) as r:
                data = await r.json(content_type=None)
            self.channels = {
                c["id"]: {"namn": c["name"], "url": c["liveaudio"]["url"]}
                for c in data["channels"]
                if c.get("liveaudio", {}).get("url")
            }
            self.fetched_at = time.time()
            log.info("Hämtade %d kanaler från Sveriges Radio", len(self.channels))
        except Exception as e:  # nätet nere: behåll gamla listan
            log.warning("Kunde inte hämta kanallistan från SR: %s", e)

    async def url_for(self, channel_id: int) -> str:
        await self.refresh()
        if channel_id in self.channels:
            return self.channels[channel_id]["url"]
        # Reserv: SR:s fasta adressmönster
        return f"https://www.sverigesradio.se/topsy/direkt/srapi/{channel_id}.mp3"


# --------------------------------------------------------------------------
# Högtalaren
# --------------------------------------------------------------------------
def is_soundtouch(conf) -> bool:
    if "SoundTouch" in (conf.device_info.model_str or ""):
        return True
    return any(s.properties.get("manufacturer") == "Bose" for s in conf.services)


class Speaker:
    def __init__(self, cfg: dict, http: aiohttp.ClientSession):
        self.mac = (cfg.get("hogtalare_mac") or "").upper()
        self.name = cfg.get("hogtalare_namn") or ""
        self.http = http
        self.conf = None  # pyatv-konfiguration
        self.ip: Optional[str] = None
        self.ws = None  # pågående kontakt med högtalarens knappar
        self.found_bose = []  # alla Bose-högtalare från senaste sökningen

    def _matches(self, conf) -> bool:
        if not self.mac:
            return False
        ids = {str(i).upper() for i in conf.all_identifiers}
        return self.mac in ids or self.mac.replace(":", "") in ids

    def _remember(self, conf) -> None:
        self.conf, self.ip = conf, str(conf.address)
        self.mac = str(conf.identifier).upper()
        self.name = conf.name
        cfg = load_config()
        new = {"hogtalare_mac": self.mac, "hogtalare_namn": self.name, "senaste_adress": self.ip}
        if any(cfg.get(k) != v for k, v in new.items()):
            cfg.update(new)
            save_config(cfg)

    async def choose(self, mac: str) -> None:
        """Byt högtalare (från inställningssidan)."""
        self.mac, self.name, self.ip, self.conf = mac.upper(), "", None, None
        cfg = load_config()
        cfg.update({"hogtalare_mac": self.mac, "hogtalare_namn": "", "senaste_adress": ""})
        save_config(cfg)
        if self.ws is not None:
            await self.ws.close()  # får lyssnaren att leta upp den nya

    async def find(self) -> bool:
        """Leta upp högtalaren på nätet. Adressen kan ha ändrats."""
        loop = asyncio.get_event_loop()
        # 1) Prova först den adress den hade senast (snabbt, och fungerar även
        #    om datorns brandvägg stoppar den vanliga sökningen).
        last = load_config().get("senaste_adress")
        if last:
            try:
                for conf in await pyatv.scan(loop, hosts=[last], timeout=4):
                    if self._matches(conf):
                        self._remember(conf)
                        log.info("Högtalaren finns kvar på %s", self.ip)
                        return True
            except Exception as e:
                log.debug("Senaste adressen svarade inte: %s", e)
        # 2) Sök på hela nätet.
        found = await pyatv.scan(loop, timeout=6)
        bose = [c for c in found if is_soundtouch(c)]
        self.found_bose = [{"mac": str(c.identifier), "namn": c.name, "adress": str(c.address)}
                           for c in bose]
        for conf in bose:
            if self._matches(conf):
                self._remember(conf)
                log.info("Hittade högtalaren '%s' på %s", conf.name, self.ip)
                return True
        for conf in bose:  # reserv: leta på namnet
            if self.name and conf.name == self.name:
                self._remember(conf)
                log.info("Hittade högtalaren via namnet på %s", self.ip)
                return True
        if not self.mac and len(bose) == 1:  # första start: ta den enda som finns
            self._remember(bose[0])
            log.info("Valde automatiskt Bose-högtalaren '%s' på %s", self.name, self.ip)
            return True
        if not self.mac and len(bose) > 1:
            log.warning("Hittade %d Bose-högtalare. Välj en på inställningssidan.", len(bose))
        else:
            log.warning("Hittade inte högtalaren på nätet")
        return False

    async def api(self, path: str) -> str:
        async with self.http.get(
            f"http://{self.ip}:8090/{path}", timeout=aiohttp.ClientTimeout(total=8)
        ) as r:
            return await r.text()

    async def volume(self) -> Optional[int]:
        try:
            m = re.search(r"<actualvolume>(\d+)</actualvolume>", await self.api("volume"))
            return int(m.group(1)) if m else None
        except Exception:
            return None

    async def set_volume(self, level: int) -> None:
        body = f"<volume>{int(level)}</volume>"
        async with self.http.post(f"http://{self.ip}:8090/volume", data=body,
                                  timeout=aiohttp.ClientTimeout(total=8)) as r:
            await r.text()


# --------------------------------------------------------------------------
# Uppspelning via AirPlay
# --------------------------------------------------------------------------
class Player:
    def __init__(self, speaker: Speaker, sr: SverigesRadio):
        self.speaker = speaker
        self.sr = sr
        self.task: Optional[asyncio.Task] = None
        self.current: Optional[dict] = None  # knappen som spelar
        self.status = "Väntar"

    async def play(self, button: str, entry: dict) -> None:
        await self.stop(quiet=True)
        self.current = {"knapp": button, **entry}
        self.task = asyncio.ensure_future(self._run(entry))

    async def stop(self, quiet: bool = False) -> None:
        if self.task and not self.task.done():
            self.task.cancel()
            try:
                await self.task
            except (asyncio.CancelledError, Exception):
                pass
        self.task = None
        if not quiet:
            self.current = None
            self.status = "Stoppad"
            log.info("Stoppade uppspelningen")

    @staticmethod
    def _speaker_hung_up(e: BaseException) -> bool:
        """Var det högtalaren som lade på (och inte radiokanalen som strulade)?"""
        seen = 0
        while e is not None and seen < 10:
            if isinstance(e, (pyatv.exceptions.ConnectionLostError, ConnectionRefusedError)):
                return True
            if "not connected to remote" in str(e) or "Connection refused" in str(e):
                return True
            e = e.__cause__ or e.__context__
            seen += 1
        return False

    async def speaker_reachable(self) -> bool:
        try:
            await self.speaker.api("info")
            return True
        except Exception:
            return False

    async def _run(self, entry: dict) -> None:
        """Spela kanalen. Försök igen om strömmen bryts."""
        failures = 0
        while True:
            atv = None
            hung_up = False
            started = time.time()
            try:
                url = await self.sr.url_for(int(entry["sr_kanal"]))
                vol = await self.speaker.volume()
                conf = self.speaker.conf
                svc = conf.get_service(Protocol.RAOP)
                svc.properties.pop("md", None)  # skicka ingen låttext: högtalaren lägger på då
                self.status = f"Startar {entry['namn']}"
                log.info("Spelar %s (%s), volym %s", entry["namn"], url, vol)
                atv = await pyatv.connect(conf, asyncio.get_event_loop(), protocol=Protocol.RAOP)
                if vol is not None:
                    await atv.audio.set_volume(float(vol))
                self.status = f"Spelar {entry['namn']}"
                await atv.stream.stream_file(url, metadata=MediaMetadata(title=entry["namn"]))
                log.warning("Strömmen tog slut av sig själv")
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.warning("Uppspelningen avbröts: %s: %s", type(e).__name__, e)
                hung_up = self._speaker_hung_up(e)
            finally:
                if atv:
                    atv.close()
            # Kom hit = strömmen bröts. Lade högtalaren på fast den går att nå?
            # Då har någon annan (t.ex. en mobil) tagit över med AirPlay: backa,
            # ta inte tillbaka den. Nästa knapptryck startar radion igen.
            if hung_up and await self.speaker_reachable():
                log.info("Högtalaren lade på (någon annan tog över). Radion backar.")
                self.status = "Någon annan tog över högtalaren"
                self.current = None
                return
            # Annars: försök igen, med längre paus om det upprepas.
            failures = 0 if time.time() - started > 60 else failures + 1
            if failures >= 6:
                self.status = f"Fel: kunde inte spela {entry['namn']}"
                log.error("Ger upp efter flera misslyckade försök")
                self.current = None
                return
            wait = min(2 ** failures, 30)
            self.status = f"Återansluter om {wait} s"
            await asyncio.sleep(wait)
            if failures >= 2:
                await self.speaker.find()


# --------------------------------------------------------------------------
# Lyssna på högtalarens knappar
# --------------------------------------------------------------------------
PRESET_RE = re.compile(r'<nowSelectionUpdated>\s*<preset id="(\d+)"')
SOURCE_RE = re.compile(r'<nowPlayingUpdated>\s*<nowPlaying [^>]*source="([A-Z_]+)"')


def _norm(s: str) -> str:
    return re.sub(r"[^a-zåäö0-9]", "", s.lower())


async def copy_presets_from_speaker(speaker: Speaker, sr: SverigesRadio) -> None:
    """Första gången: ge knapparna samma kanaler som högtalaren redan har sparade."""
    cfg = load_config()
    if cfg.get("knappar"):
        return
    knappar = {}
    try:
        xml = await speaker.api("presets")
        await sr.refresh()
        by_name = {_norm(v["namn"]): k for k, v in sr.channels.items()}
        for pid, name in re.findall(r'<preset id="(\d+)".*?<itemName>([^<]*)</itemName>', xml, re.S):
            ch = by_name.get(_norm(name))
            if ch:
                knappar[pid] = {"namn": sr.channels[ch]["namn"], "sr_kanal": ch}
    except Exception as e:
        log.warning("Kunde inte läsa högtalarens sparade knappar: %s", e)
    if not knappar:
        knappar = {"1": {"namn": "P1", "sr_kanal": 132}, "2": {"namn": "P2", "sr_kanal": 163},
                   "3": {"namn": "P3", "sr_kanal": 164}}
    cfg = load_config()
    cfg["knappar"] = knappar
    save_config(cfg)
    log.info("Knapparna fick: %s", {k: v["namn"] for k, v in sorted(knappar.items())})


async def listen_buttons(speaker: Speaker, player: Player, sr: SverigesRadio,
                         http: aiohttp.ClientSession):
    while True:
        try:
            if not speaker.ip and not await speaker.find():
                await asyncio.sleep(30)
                continue
            await copy_presets_from_speaker(speaker, sr)
            async with http.ws_connect(f"ws://{speaker.ip}:8080/", protocols=["gabbo"],
                                       heartbeat=30) as ws:
                speaker.ws = ws
                log.info("Lyssnar på högtalarens knappar")
                async for msg in ws:
                    if msg.type != aiohttp.WSMsgType.TEXT:
                        continue
                    await handle_event(msg.data, player)
            speaker.ws = None
            log.warning("Kontakten med högtalaren bröts")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning("Ingen kontakt med högtalaren: %s", e)
        speaker.ws = None
        speaker.ip = None  # leta upp den igen (adressen kan ha bytts)
        await asyncio.sleep(5)


async def handle_event(xml: str, player: Player) -> None:
    m = PRESET_RE.search(xml)
    if m:
        button = m.group(1)
        entry = load_config()["knappar"].get(button)
        log.info("Knapp %s trycktes", button)
        if entry:
            await player.play(button, entry)
        return
    m = SOURCE_RE.search(xml)
    if m:
        source = m.group(1)
        # Avstängd, eller någon bytte till Bluetooth/AUX: sluta skicka radio.
        if source not in ("AIRPLAY", "INVALID_SOURCE") and player.task:
            log.info("Högtalaren bytte till %s", source)
            await player.stop()


# --------------------------------------------------------------------------
# Inställningssida
# --------------------------------------------------------------------------
def make_web_app(speaker: Speaker, player: Player, sr: SverigesRadio) -> web.Application:
    app = web.Application()

    async def index(_req):
        return web.FileResponse(HERE / "installningar.html")

    async def get_state(_req):
        await sr.refresh()
        cfg = load_config()
        return web.json_response({
            "status": player.status,
            "spelar": player.current,
            "hogtalare": speaker.ip,
            "hogtalare_namn": speaker.name,
            "hogtalare_mac": speaker.mac,
            "hittade_bose": speaker.found_bose,
            "volym": await speaker.volume() if speaker.ip else None,
            "knappar": cfg["knappar"],
            "kanaler": sorted(({"id": k, "namn": v["namn"]} for k, v in sr.channels.items()),
                              key=lambda c: c["namn"]),
        })

    async def post_buttons(req):
        data = await req.json()
        cfg = load_config()
        knappar = {}
        for b in map(str, range(1, 7)):
            ch = data.get(b)
            if ch:
                ch = int(ch)
                namn = sr.channels.get(ch, {}).get("namn", f"Kanal {ch}")
                knappar[b] = {"namn": namn, "sr_kanal": ch}
        cfg["knappar"] = knappar
        save_config(cfg)
        log.info("Sparade nya knappval: %s", {k: v["namn"] for k, v in knappar.items()})
        return web.json_response({"ok": True})

    async def post_play(req):
        b = (await req.json()).get("knapp")
        entry = load_config()["knappar"].get(str(b))
        if not entry:
            return web.json_response({"ok": False}, status=400)
        await player.play(str(b), entry)
        return web.json_response({"ok": True})

    async def post_scan(_req):
        found = await pyatv.scan(asyncio.get_event_loop(), timeout=6)
        speaker.found_bose = [{"mac": str(c.identifier), "namn": c.name, "adress": str(c.address)}
                              for c in found if is_soundtouch(c)]
        return web.json_response(speaker.found_bose)

    async def post_choose(req):
        mac = (await req.json()).get("mac", "")
        await player.stop()
        await speaker.choose(mac)
        return web.json_response({"ok": True})

    async def post_stop(_req):
        await player.stop()
        return web.json_response({"ok": True})

    async def post_volume(req):
        level = int((await req.json())["volym"])
        await speaker.set_volume(max(0, min(100, level)))
        return web.json_response({"ok": True})

    app.router.add_get("/", index)
    app.router.add_get("/api/state", get_state)
    app.router.add_post("/api/knappar", post_buttons)
    app.router.add_post("/api/spela", post_play)
    app.router.add_post("/api/stopp", post_stop)
    app.router.add_post("/api/valj_hogtalare", post_choose)
    app.router.add_post("/api/sok", post_scan)
    app.router.add_post("/api/volym", post_volume)
    return app


# --------------------------------------------------------------------------
async def main() -> None:
    cfg = load_config()
    async with aiohttp.ClientSession() as http:
        sr = SverigesRadio(http)
        speaker = Speaker(cfg, http)
        player = Player(speaker, sr)
        await sr.refresh(force=True)

        runner = web.AppRunner(make_web_app(speaker, player, sr))
        await runner.setup()
        port = int(cfg.get("installningssida_port", 8742))
        await web.TCPSite(runner, "0.0.0.0", port).start()
        log.info("Inställningssidan: http://localhost:%d", port)

        await listen_buttons(speaker, player, sr, http)


def setup_logging() -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    fh = logging.handlers.RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=2,
                                              encoding="utf-8")
    fh.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(logging.WARNING)
    root.addHandler(fh)
    if sys.stdout:  # finns inte när programmet körs dolt (pythonw)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        root.addHandler(sh)
    log.setLevel(logging.INFO)


if __name__ == "__main__":
    setup_logging()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
