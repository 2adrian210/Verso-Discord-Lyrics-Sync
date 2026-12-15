import argparse
import asyncio
import json
import math
import os
import sys
import re
import threading
import time

import requests
import syncedlyrics
from datetime import datetime, timezone

import lang
from lang import t

if sys.platform == "linux":
    from linux_media import MediaManager, PlaybackStatus
else:
    # winrt foi dividido em vários pacotes; "winsdk" empacota tudo num só.
    # Tentamos os dois para facilitar a instalacao.
    try:
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as MediaManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
        )
    except ImportError:  # pragma: no cover
        from winsdk.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as MediaManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
        )


# ---------------------------------------------------------------------------
# Token
# ---------------------------------------------------------------------------
def _app_dir():
    """Pasta de dados do usuário, preservada entre instalações e atualizações."""
    from app_paths import runtime_path
    return os.fspath(runtime_path())


def _token_file():
    return os.path.join(_app_dir(), "token.txt")


def load_token():
    """Le o token do ambiente (DISCORD_TOKEN) ou da pasta de dados do usuário.

    NUNCA cole seu token direto no codigo: assim ele nao vaza se voce
    compartilhar/subir o arquivo pra algum lugar.
    """
    token = os.environ.get("DISCORD_TOKEN", "").strip()
    if token:
        return token

    path = _token_file()
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            stored = f.read().strip()
        if sys.platform == "linux" and stored:
            try:
                if stored.startswith("keyring:"):
                    import base64
                    from linux_secrets import protect
                    return protect(base64.b64decode(stored[8:], validate=True), decrypt=True).decode("utf-8")
                # Migrate a legacy local token to the desktop keyring.
                save_token(stored)
            except (OSError, ValueError):
                return ""
        return stored

    return ""


def save_token(token):
    if sys.platform == "linux":
        import base64
        import hashlib
        from pathlib import Path
        from linux_secrets import protect
        path = Path(_token_file())
        if not token.strip():
            path.unlink(missing_ok=True)
            return
        reference = 'active-' + hashlib.sha256(str(path).encode()).hexdigest()
        protected = protect(token.strip().encode('utf-8'), reference=reference)
        temporary = path.with_suffix('.tmp')
        temporary.write_text('keyring:' + base64.b64encode(protected).decode('ascii'), encoding='ascii')
        temporary.chmod(0o600)
        os.replace(temporary, path)
        return
    with open(_token_file(), "w", encoding="ascii", errors="ignore") as f:
        f.write(token.strip())


DISCORD_TOKEN = load_token()

# Modo preview: mostra a letra no terminal sem tocar no Discord.
PREVIEW = False

# Controles usados pelo tray app (tray.py): pausar limpa o status sem sair;
# STOP_EVENT encerra o main_loop (que limpa o status no finally).
PAUSED = False
STOP_EVENT = threading.Event()

# True so quando ha um terminal real. Fica False ao rodar via pythonw
# (escondido) ou com a saida redirecionada -> evita lixo no terminal e o
# "flash" de janela do cls no boot. As atualizacoes do Discord continuam.
try:
    INTERACTIVE = bool(sys.stdout) and sys.stdout.isatty()
except Exception:
    INTERACTIVE = False


# ---------------------------------------------------------------------------
# Intervalo de atualizacao (limitador de frequencia)   <- EDITE AQUI SE QUISER
# ---------------------------------------------------------------------------
# Intervalo configurável, sujeito também aos limites informados pelo Discord.
# Nenhum intervalo torna a automação de conta pessoal permitida pelo Discord.
# Dentro dessa faixa
# voce escolhe o valor com --interval, com configurar_intervalo.bat, ou editando
# o arquivo interval.txt (na pasta de dados do usuário).
MIN_INTERVAL = 1.0        # mínimo configurável; não é uma garantia de limite da API
MAX_INTERVAL = 3600.0     # mais devagar permitido, em segundos
DEFAULT_INTERVAL = 5.0


def _interval_file():
    return os.path.join(_app_dir(), "interval.txt")


def clamp_interval(value):
    return max(MIN_INTERVAL, min(MAX_INTERVAL, value))


def load_interval():
    """Le o intervalo salvo (interval.txt), sempre dentro da faixa permitida."""
    path = _interval_file()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return clamp_interval(float(f.read().strip().replace(",", ".")))
        except Exception:
            pass
    return DEFAULT_INTERVAL


def save_interval(value):
    with open(_interval_file(), "w", encoding="ascii", errors="ignore") as f:
        f.write(f"{clamp_interval(value):g}")


def _lang_file():
    return os.path.join(_app_dir(), "lang.txt")


def load_lang_pref():
    path = _lang_file()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            pass
    return ""


def save_lang_pref(code):
    with open(_lang_file(), "w", encoding="ascii", errors="ignore") as f:
        f.write(code)


# ---------------------------------------------------------------------------
# Terminal helpers
# ---------------------------------------------------------------------------
def hide_cursor():
    if not INTERACTIVE:
        return
    sys.stdout.write("\033[?25l")
    sys.stdout.flush()


def show_cursor():
    if not INTERACTIVE:
        return
    sys.stdout.write("\033[?25h")
    sys.stdout.flush()


def clear_line_area():
    if not INTERACTIVE:
        return
    sys.stdout.write("\033[H\033[J")
    sys.stdout.flush()


# ---------------------------------------------------------------------------
# Lyric cleanup
# ---------------------------------------------------------------------------
def clean_lyric(text):
    if not text:
        return None

    text = text.replace("\r", "").strip()

    # descarta linhas que parecem metadata/credito
    if "/" in text and len(text) > 40:
        return None

    if re.search(r"[a-z][A-Z][a-z]", text):
        return None

    if len(text) > 80:
        return None

    # descarta se mais de 40% for simbolo/numero
    if len(re.sub(r"[a-zA-Z ]", "", text)) > len(text) * 0.4:
        return None

    return text


def fix_joined_words(text):
    if not text:
        return text
    return re.sub(r"([a-z])([A-Z])", r"\1 \2", text)


def trim(text, max_len=70):
    if not text:
        return text
    return text[:max_len]


def parse_lrc(lrc_string):
    """Converte uma string .lrc em lista (timestamp_segundos, texto) ordenada."""
    lyrics = []
    if not lrc_string:
        return lyrics

    for line in lrc_string.splitlines():
        match = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)", line)
        if match:
            m = int(match.group(1))
            s = float(match.group(2))
            text = match.group(3).strip()
            lyrics.append((m * 60 + s, text))

    return sorted(lyrics, key=lambda x: x[0])


# ---------------------------------------------------------------------------
# Limpeza do titulo (melhora a busca da letra, ex.: YouTube)
# ---------------------------------------------------------------------------
_NOISE = re.compile(
    r"(official|videoclip|video|audio|lyric|lyrics|letra|legendado|legenda|"
    r"sub\s*espanol|tradu[cç][aã]o|m/?v|\bhd\b|\bhq\b|\b4k\b|\b8k\b|"
    r"visuali[sz]er|explicit|clean\s*version|remaster(ed)?|color\s*coded|"
    r"nightcore|slowed|reverb|sped\s*up|extended\s*mix|free\s*download|"
    r"download|prod\.?)",
    re.IGNORECASE,
)


def _strip_noise_brackets(text):
    for pat in (r"\([^()]*\)", r"\[[^\[\]]*\]", r"【[^】]*】"):
        text = re.sub(pat, lambda m: "" if _NOISE.search(m.group(0)) else m.group(0), text)
    return text


def _clean_artist(a):
    a = re.sub(r"\s*-\s*topic\s*$", "", a, flags=re.IGNORECASE)
    a = re.sub(r"\bvevo\b", "", a, flags=re.IGNORECASE)
    a = re.sub(r"\bofficial\b", "", a, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", a).strip()


def clean_for_search(title, artist):
    """Limpa titulo/artista (YouTube etc.) e devolve (titulo, artista, busca)."""
    title = _strip_noise_brackets(title or "")
    title = re.sub(r"\b(feat\.?|ft\.?|featuring)\b.*$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s*\|.*$", "", title)
    title = re.sub(
        r"\s*\b(official|music|lyric|lyrics|video|audio|mv|visualizer|hd|hq|4k)\b"
        r"(\s+\b(official|music|lyric|lyrics|video|audio|mv|visualizer|hd|hq|4k)\b)*\s*$",
        "", title, flags=re.IGNORECASE,
    )
    artist = _clean_artist(artist or "")
    title = re.sub(r"\s+", " ", title).strip(" -–—\t'\"")
    # YouTube costuma ser "Artista - Musica": separa e usa isso
    if " - " in title:
        left, right = title.split(" - ", 1)
        left, right = left.strip(), right.strip()
        if left and right:
            artist, title = left, right
    title = title.strip(" -–—'\"")
    artist = artist.strip(" -–—'\"")
    return title, artist, (title + " " + artist).strip()


# ---------------------------------------------------------------------------
# Discord
# ---------------------------------------------------------------------------
_SETTINGS_URL = "https://discord.com/api/v9/users/@me/settings"
_STATUS_SEND_LOCK = threading.Lock()
_STATUS_TOKEN = ""
_STATUS_COOLDOWN_UNTIL = 0.0
_STATUS_AUTH_BLOCKED = False


def _delay_seconds(value):
    try:
        number = float(value)
        return number if math.isfinite(number) and number > 0 else 0.0
    except (TypeError, ValueError):
        return 0.0


def discord_status_delay():
    """Tempo restante de pausa exigida pelo servidor para a conta atual."""
    if PREVIEW:
        return 0.0
    with _STATUS_SEND_LOCK:
        if DISCORD_TOKEN != _STATUS_TOKEN:
            return 0.0
        if _STATUS_AUTH_BLOCKED:
            return math.inf
        return max(0.0, _STATUS_COOLDOWN_UNTIL - time.monotonic())


def status_payload(text, emoji=None):
    """Monta o status, inclusive a remoção de um emoji usado anteriormente."""
    if not text:
        return {"custom_status": None}
    status = {"text": str(text)[:128], "emoji_id": None, "emoji_name": None}
    if isinstance(emoji, dict) and emoji.get("name"):
        name = str(emoji["name"])[:64]
        emoji_id = str(emoji.get("id") or "")
        if emoji_id.isdigit():
            status.update(emoji_id=emoji_id, emoji_name=name)
        elif not emoji_id:
            status["emoji_name"] = name
    return {"custom_status": status}


def update_discord_status(text, emoji=None):
    """Envia uma vez e confirma sucesso; nunca ignora uma pausa exigida pela API."""
    global _STATUS_TOKEN, _STATUS_COOLDOWN_UNTIL, _STATUS_AUTH_BLOCKED
    if PREVIEW:
        return True
    token = DISCORD_TOKEN
    if not token:
        return False
    with _STATUS_SEND_LOCK:
        if token != _STATUS_TOKEN:
            _STATUS_TOKEN = token
            _STATUS_COOLDOWN_UNTIL = 0.0
            _STATUS_AUTH_BLOCKED = False
        if _STATUS_AUTH_BLOCKED:
            STOP_EVENT.set()
            return False
        if time.monotonic() < _STATUS_COOLDOWN_UNTIL:
            return False
        try:
            response = requests.patch(
                _SETTINGS_URL,
                headers={"authorization": token, "content-type": "application/json"},
                json=status_payload(text, emoji), timeout=5,
            )
        except requests.RequestException:
            _STATUS_COOLDOWN_UNTIL = time.monotonic() + MIN_INTERVAL
            return False
        now = time.monotonic()
        response_headers = response.headers
        reset_after = _delay_seconds(response_headers.get("X-RateLimit-Reset-After"))
        if str(response_headers.get("X-RateLimit-Remaining")) == "0" and reset_after:
            _STATUS_COOLDOWN_UNTIL = max(_STATUS_COOLDOWN_UNTIL, now + reset_after + 0.05)
        if response.status_code == 429:
            try:
                retry_after = _delay_seconds(response.json().get("retry_after"))
            except (ValueError, TypeError, AttributeError):
                retry_after = 0.0
            retry_after = max(retry_after, _delay_seconds(response_headers.get("Retry-After")), reset_after)
            _STATUS_COOLDOWN_UNTIL = max(_STATUS_COOLDOWN_UNTIL, now + (retry_after or MIN_INTERVAL) + 0.05)
            return False
        if response.status_code in (401, 403):
            _STATUS_AUTH_BLOCKED = True
            STOP_EVENT.set()
            if INTERACTIVE:
                print("\n" + (t("token_invalid_401") if response.status_code == 401 else "O Discord recusou a atualização de status."))
            return False
        return 200 <= response.status_code < 300


# ---------------------------------------------------------------------------
# Windows media
# ---------------------------------------------------------------------------
async def get_media_info():
    try:
        sessions = await MediaManager.request_async()
        session = sessions.get_current_session()

        if session:
            props = await session.try_get_media_properties_async()
            playback = session.get_playback_info()
            timeline = session.get_timeline_properties()

            now = datetime.now(timezone.utc)
            diff = max(0, (now - timeline.last_updated_time).total_seconds()) if playback.playback_status == PlaybackStatus.PLAYING else 0

            return {
                "title": props.title,
                "artist": props.artist,
                "position": timeline.position.total_seconds() + diff,
                "status": playback.playback_status,
            }
    except Exception:
        pass

    return {"status": None}


def render(song, artist, pos, lyric):
    if not INTERACTIVE:
        return

    m, s = divmod(int(pos), 60)

    if PREVIEW:
        print(t("preview_banner") + "\n")

    print(f"{t('lbl_song')}: {song}")
    print(f"{t('lbl_artist')}: {artist}")
    print(f"{t('lbl_time')}: {m:02d}:{s:02d}")
    print(f"{t('lbl_lyrics')}: {trim(lyric) if lyric else '...'}")


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
_SYNC_DEFAULTS = {
    "lyricsDelayMs": 0,
    "emojiEnabled": True,
    "selectedEmoji": {"id": None, "name": "\U0001f3b5", "animated": False},
    "idleEnabled": False,
    "idleText": "Pausado.",
    "instrumentalEnabled": True,
    "instrumentalText": "{title} — {artist}",
}
_options_cache = {"stamp": None, "data": {}}


def load_sync_options(options_provider=None):
    """Lê preferências atualizadas, inclusive no modo oculto e no tray."""
    options = _SYNC_DEFAULTS.copy()
    settings = None
    if options_provider is not None:
        try:
            settings = options_provider()
        except Exception:
            pass
    if not isinstance(settings, dict):
        path = os.path.join(_app_dir(), "ui-settings.json")
        try:
            stamp = os.stat(path).st_mtime_ns
            if stamp != _options_cache["stamp"]:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                _options_cache.update(stamp=stamp, data=data if isinstance(data, dict) else {})
            settings = _options_cache["data"]
        except (OSError, ValueError):
            settings = {}
    options.update(settings)
    try:
        delay = float(options["lyricsDelayMs"])
        options["lyricsDelayMs"] = max(-5000, min(5000, delay)) if math.isfinite(delay) else 0
    except (TypeError, ValueError):
        options["lyricsDelayMs"] = 0
    return options


def lyric_at_position(entries, position, delay_ms=0):
    """Delay positivo atrasa a letra; negativo adianta. Não antecipa a primeira linha."""
    effective = position - delay_ms / 1000.0
    active = None
    for timestamp, text in entries:
        if timestamp > effective:
            break
        active = text
    return fix_joined_words(clean_lyric(active))


def build_status(info, line, options, playing):
    """Escolhe a letra, o texto instrumental ou o texto de pausa sem publicar nada."""
    if not playing:
        text = str(options.get("idleText") or "").strip() if options.get("idleEnabled") else ""
    elif line:
        text = str(line).strip()
    elif options.get("instrumentalEnabled"):
        text = str(options.get("instrumentalText") or "")
        text = text.replace("{title}", str(info.get("title") or ""))
        text = text.replace("{artist}", str(info.get("artist") or ""))
        text = text.strip(" \t\r\n—–-")
    else:
        text = ""
    if not text:
        return None, None
    emoji = options.get("selectedEmoji") if options.get("emojiEnabled") else None
    return text[:128], emoji if isinstance(emoji, dict) else None


def _status_signature(text, emoji):
    if not text:
        return None, None, None
    return text, (emoji or {}).get("id"), (emoji or {}).get("name")


async def main_loop(min_interval, on_update=None, options_provider=None):
    from lyric_cache import LyricLookup, NEGATIVE_TTL, POSITIVE_TTL, track_key

    min_interval = clamp_interval(min_interval)
    current_song = None
    current_key = None
    query = ""
    lookup_pending = False
    refresh_after = 0.0
    current_lyrics = []
    current_line = None      # ultima linha mostrada no terminal
    disp_title = ""          # titulo/artista ja limpos (para o fallback)
    disp_artist = ""

    sent_signature = None   # Só é confirmado após uma resposta HTTP bem-sucedida.
    last_sent = 0.0          # time.monotonic() do ultimo envio
    send_task = None         # envio em andamento (para nao sobrepor)
    pending_signature = None
    lookup = LyricLookup(_app_dir(), syncedlyrics.search)

    if update_discord_status(None):
        sent_signature = _status_signature(None, None)
    last_sent = time.monotonic()

    if INTERACTIVE:
        os.system("cls" if os.name == "nt" else "clear")
        hide_cursor()
        print(t("detecting_music"))

    try:
        while not STOP_EVENT.is_set():
            options = load_sync_options(options_provider)
            info = {"status": None} if PAUSED else await get_media_info()
            status = info.get("status")
            playing = status == PlaybackStatus.PLAYING

            if not playing:
                current_line = None
                if on_update:
                    on_update(None, None)
            else:
                song_id = (info.get("title", ""), info.get("artist", ""))

                if song_id != current_song:
                    current_song = song_id
                    current_line = None
                    lookup.cancel_pending()

                    disp_title, disp_artist, query = clean_for_search(
                        info["title"], info["artist"]
                    )
                    current_key = track_key(disp_title, disp_artist)
                    cached = lookup.cache.get(current_key)
                    current_lyrics = parse_lrc(cached.lrc) if cached and cached.lrc else []
                    lookup_pending = False
                    refresh_after = time.monotonic() + (
                        POSITIVE_TTL if cached and cached.fresh and cached.lrc
                        else NEGATIVE_TTL if cached and cached.fresh else 0
                    )

                # Uma busca antiga só alimenta o cache da própria faixa. Nunca
                # substitui letra, metadados ou status da faixa que está tocando.
                completed = lookup.poll(current_key)
                if completed is not None:
                    lookup_pending = False
                    refresh_after = time.monotonic() + (POSITIVE_TTL if completed.lrc else NEGATIVE_TTL)
                    if completed.lrc:
                        current_lyrics = parse_lrc(completed.lrc)
                if not lookup_pending and time.monotonic() >= refresh_after:
                    # Não aguarda a rede: título, faixa e seek continuam a
                    # acompanhar a mídia enquanto no máximo 2 buscas rodam.
                    lookup_pending = lookup.request(current_key, query)
                    if not lookup_pending:
                        refresh_after = time.monotonic() + NEGATIVE_TTL

                pos = info["position"]

                active = lyric_at_position(current_lyrics, pos, options["lyricsDelayMs"])
                if on_update:
                    on_update(info, active)

                # O terminal acompanha em tempo real (so o envio ao Discord
                # e que respeita o limitador de frequencia, mais abaixo).
                if active != current_line:
                    current_line = active
                    clear_line_area()
                    render(info["title"], info["artist"], pos, current_line)

            display_info = dict(info, title=disp_title or info.get("title", ""), artist=disp_artist or info.get("artist", ""))
            desired_text, desired_emoji = build_status(display_info, current_line, options, playing)
            desired_signature = _status_signature(desired_text, desired_emoji)

            # ---- limitador de frequencia ----
            # Atualiza o Discord no maximo 1x a cada `min_interval` segundos,
            # sempre com o texto mais recente, sem sobrepor um envio no outro.
            now = time.monotonic()
            if send_task is not None and send_task.done():
                try:
                    if send_task.result():
                        sent_signature = pending_signature
                except Exception:
                    pass
                send_task = None
            free = send_task is None
            if desired_signature != sent_signature and free and not STOP_EVENT.is_set() and (now - last_sent) >= min_interval and discord_status_delay() <= 0:
                pending_signature = desired_signature
                last_sent = now
                send_task = asyncio.create_task(
                    asyncio.to_thread(update_discord_status, desired_text, desired_emoji)
                )

            await asyncio.sleep(0.3 if playing else 1)

    finally:
        # Descarta buscas ainda na fila; provedores lentos não prendem a saída.
        lookup.close()
        show_cursor()
        if send_task is not None:
            await send_task
        update_discord_status(None)


def main():
    global PREVIEW

    # Evita travar ao imprimir letras com emoji/acentos fora do cp1252 em
    # consoles do Windows (e mostra os caracteres certos no Windows Terminal).
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    # Resolve o idioma cedo (antes do parser), para a ajuda ja sair traduzida:
    # preferencia salva (lang.txt) > variavel de ambiente > auto-deteccao.
    # Um --lang/--set-lang no argv tem prioridade.
    pref = load_lang_pref() or os.environ.get("DISCORD_LYRICS_LANG", "")
    if pref:
        lang.set_lang(pref)
    for i, a in enumerate(sys.argv):
        if a in ("-L", "--lang", "--set-lang") and i + 1 < len(sys.argv):
            lang.set_lang(sys.argv[i + 1])
        elif a.startswith("--lang=") or a.startswith("--set-lang="):
            lang.set_lang(a.split("=", 1)[1])

    parser = argparse.ArgumentParser(description=t("arg_desc"))
    parser.add_argument("-p", "--preview", action="store_true",
                        help=t("arg_preview_win"))
    parser.add_argument(
        "-i", "--interval", type=float, default=None,
        help=t("arg_interval", min=f"{MIN_INTERVAL:g}", max=f"{MAX_INTERVAL:g}",
               default=f"{DEFAULT_INTERVAL:g}"),
    )
    parser.add_argument("--set-interval", type=float, default=None,
                        metavar="SEGUNDOS", help=t("arg_set_interval"))
    parser.add_argument("-L", "--lang", default=None, metavar="CODIGO",
                        help=t("arg_lang"))
    parser.add_argument("--set-lang", default=None, metavar="CODIGO",
                        help=t("arg_set_lang"))
    args = parser.parse_args()
    PREVIEW = args.preview

    # --set-lang: salva o idioma e sai
    if args.set_lang is not None:
        lang.set_lang(args.set_lang)
        try:
            save_lang_pref(lang.get_lang())
        except Exception:
            pass
        print(t("lang_set", lang=lang.get_lang()))
        return

    # --lang: usa neste run e fica salvo
    if args.lang is not None:
        lang.set_lang(args.lang)
        try:
            save_lang_pref(lang.get_lang())
        except Exception:
            pass

    # --set-interval: so grava o valor e sai (usado pelo configurar_intervalo.bat)
    if args.set_interval is not None:
        v = clamp_interval(args.set_interval)
        try:
            save_interval(v)
            print(t("interval_saved_exit", v=f"{v:g}",
                    min=f"{MIN_INTERVAL:g}", max=f"{MAX_INTERVAL:g}"))
        except Exception as e:
            print(t("interval_save_failed", error=e))
        return

    # intervalo desta execucao: --interval (e persiste) ou o valor salvo
    if args.interval is not None:
        min_interval = clamp_interval(args.interval)
        if min_interval != args.interval:
            print(t("interval_out_of_range", v=f"{min_interval:g}",
                    min=f"{MIN_INTERVAL:g}", max=f"{MAX_INTERVAL:g}"))
        try:
            save_interval(min_interval)
            print(t("interval_set_running", v=f"{min_interval:g}"))
        except Exception:
            pass
    else:
        min_interval = load_interval()

    global DISCORD_TOKEN

    # Primeira execucao sem token: se houver terminal, pede e salva.
    if not PREVIEW and not DISCORD_TOKEN:
        can_ask = INTERACTIVE and getattr(sys.stdin, "isatty", lambda: False)()
        if can_ask:
            print(t("token_none_yet"))
            print(t("token_paste_prompt"))
            print(t("token_local_note"))
            try:
                entered = input("> ").strip()
            except EOFError:
                entered = ""
            if entered:
                try:
                    save_token(entered)
                    DISCORD_TOKEN = entered
                    print(t("token_saved_starting") + "\n")
                except Exception as e:
                    print(t("token_save_failed", error=e))

    if not PREVIEW and not DISCORD_TOKEN:
        print(t("token_not_found"))
        sys.exit(1)

    try:
        asyncio.run(main_loop(min_interval))
    except KeyboardInterrupt:
        show_cursor()
        update_discord_status(None)
        sys.exit(0)


if __name__ == "__main__":
    main()
