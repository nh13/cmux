#!/usr/bin/env python3
"""Explicit unavailable providers never fall through to another Claude executable."""

import itertools
from pathlib import Path
import subprocess
import tempfile
import unittest


WRAPPER = Path(__file__).resolve().parents[1] / "Resources/bin/cmux-claude-wrapper"
CHECKPOINT = "22222222-2222-4222-8222-222222222222"

# Extra environment per wrapper context. Every mode except "outside" runs inside
# a cmux surface whose socket is not connected ("stale-socket" adds nothing more).
MODE_ENV = {
    "outside": {},
    "stale-socket": {},
    "restore": {"CMUX_AGENT_RESTORE_LAUNCH": f"claude:{CHECKPOINT}"},
    "hooks-disabled": {"CMUX_CLAUDE_HOOKS_DISABLED": "1"},
}
STATES = ("missing", "dangling", "nonexecutable", "directory")


# Golden diagnostics for every language supported by the app.
DIAGNOSTICS = {
    "en": (
        "Error: Claude binary path is not an executable file: ",
        "Repair the configured launcher path, then retry.",
    ),
    "ar": (
        (
            "\u062e\u0637\u0623: \u0645\u0633\u0627\u0631 \u0628\u0631\u0646\u0627\u0645\u062c Cl"
            "aude \u0644\u0627 \u064a\u0634\u064a\u0631 \u0625\u0644\u0649 \u0645\u0644\u0641 "
            "\u0642\u0627\u0628\u0644 \u0644\u0644\u062a\u0646\u0641\u064a\u0630: "
        ),
        (
            "\u0623\u0635\u0644\u062d \u0645\u0633\u0627\u0631 \u0628\u0631\u0646\u0627\u0645"
            "\u062c \u0627\u0644\u062a\u0634\u063a\u064a\u0644 \u0627\u0644\u0645\u0636\u0628"
            "\u0648\u0637\u060c \u062b\u0645 \u0623\u0639\u062f \u0627\u0644\u0645\u062d\u0627"
            "\u0648\u0644\u0629."
        ),
    ),
    "bs": (
        "Gre\u0161ka: putanja do programa Claude ne vodi do izvr\u0161ne datoteke: ",
        "Ispravite pode\u0161enu putanju pokreta\u010da, pa poku\u0161ajte ponovo.",
    ),
    "da": (
        "Fejl: stien til Claude peger ikke p\u00e5 en eksekverbar fil: ",
        "Ret den konfigurerede sti til startprogrammet, og pr\u00f8v igen.",
    ),
    "de": (
        "Fehler: Der Pfad zu Claude verweist nicht auf eine ausf\u00fchrbare Datei: ",
        "Korrigieren Sie den konfigurierten Starterpfad und versuchen Sie es erneut.",
    ),
    "es": (
        "Error: la ruta del programa Claude no corresponde a un archivo ejecutable: ",
        "Corrige la ruta configurada del lanzador y vuelve a intentarlo.",
    ),
    "fr": (
        (
            "Erreur : le chemin du programme Claude ne correspond pas \u00e0 un fichier ex\u00e9c"
            "utable : "
        ),
        "Corrigez le chemin du lanceur configur\u00e9, puis r\u00e9essayez.",
    ),
    "it": (
        "Errore: il percorso del programma Claude non indica un file eseguibile: ",
        "Correggi il percorso del programma di avvio configurato, quindi riprova.",
    ),
    "ja": (
        (
            "\u30a8\u30e9\u30fc: Claude \u30d0\u30a4\u30ca\u30ea\u306e\u30d1\u30b9\u304c\u5b9f"
            "\u884c\u53ef\u80fd\u306a\u30d5\u30a1\u30a4\u30eb\u3092\u6307\u3057\u3066\u3044\u307e"
            "\u305b\u3093: "
        ),
        (
            "\u8a2d\u5b9a\u3055\u308c\u305f\u30e9\u30f3\u30c1\u30e3\u30fc\u306e\u30d1\u30b9\u3092"
            "\u4fee\u6b63\u3057\u3066\u304b\u3089\u3001\u518d\u8a66\u884c\u3057\u3066\u304f\u3060"
            "\u3055\u3044\u3002"
        ),
    ),
    "km": (
        (
            "\u1780\u17c6\u17a0\u17bb\u179f\u17d6 \u1795\u17d2\u179b\u17bc\u179c\u1791\u17c5"
            "\u1780\u17b6\u1793\u17cb\u1780\u1798\u17d2\u1798\u179c\u17b7\u1792\u17b8 Claude "
            "\u1798\u17b7\u1793\u1798\u17c2\u1793\u1787\u17b6\u17af\u1780\u179f\u17b6\u179a\u178a"
            "\u17c2\u179b\u17a2\u17b6\u1785\u178a\u17c6\u178e\u17be\u179a\u1780\u17b6\u179a\u1794"
            "\u17b6\u1793\u1791\u17c1\u17d6 "
        ),
        (
            "\u1780\u17c2\u178f\u1798\u17d2\u179a\u17bc\u179c\u1795\u17d2\u179b\u17bc\u179c\u1780"
            "\u1798\u17d2\u1798\u179c\u17b7\u1792\u17b8\u1794\u17be\u1780\u178a\u17c6\u178e\u17be"
            "\u179a\u1780\u17b6\u179a\u178a\u17c2\u179b\u1794\u17b6\u1793\u1780\u17c6\u178e\u178f"
            "\u17cb \u179a\u17bd\u1785\u179f\u17b6\u1780\u179b\u17d2\u1794\u1784\u1798\u17d2"
            "\u178a\u1784\u1791\u17c0\u178f\u17d4"
        ),
    ),
    "ko": (
        (
            "\uc624\ub958: Claude \ubc14\uc774\ub108\ub9ac \uacbd\ub85c\uac00 \uc2e4\ud589 \uac00"
            "\ub2a5\ud55c \ud30c\uc77c\uc744 \uac00\ub9ac\ud0a4\uc9c0 \uc54a\uc2b5\ub2c8\ub2e4: "
        ),
        (
            "\uc124\uc815\ub41c \uc2e4\ud589 \ud504\ub85c\uadf8\ub7a8 \uacbd\ub85c\ub97c \uc218"
            "\uc815\ud55c \ud6c4 \ub2e4\uc2dc \uc2dc\ub3c4\ud558\uc138\uc694."
        ),
    ),
    "nb": (
        "Feil: banen til Claude peker ikke til en kj\u00f8rbar fil: ",
        "Rett den konfigurerte banen til startprogrammet, og pr\u00f8v igjen.",
    ),
    "pl": (
        "B\u0142\u0105d: \u015bcie\u017cka programu Claude nie wskazuje pliku wykonywalnego: ",
        (
            "Popraw skonfigurowan\u0105 \u015bcie\u017ck\u0119 programu uruchamiaj\u0105cego i sp"
            "r\u00f3buj ponownie."
        ),
    ),
    "pt-BR": (
        "Erro: o caminho do programa Claude n\u00e3o aponta para um arquivo execut\u00e1vel: ",
        "Corrija o caminho configurado do inicializador e tente novamente.",
    ),
    "ru": (
        (
            "\u041e\u0448\u0438\u0431\u043a\u0430: \u043f\u0443\u0442\u044c \u043a Claude \u043d"
            "\u0435 \u0443\u043a\u0430\u0437\u044b\u0432\u0430\u0435\u0442 \u043d\u0430 \u0438"
            "\u0441\u043f\u043e\u043b\u043d\u044f\u0435\u043c\u044b\u0439 \u0444\u0430\u0439"
            "\u043b: "
        ),
        (
            "\u0418\u0441\u043f\u0440\u0430\u0432\u044c\u0442\u0435 \u043d\u0430\u0441\u0442"
            "\u0440\u043e\u0435\u043d\u043d\u044b\u0439 \u043f\u0443\u0442\u044c \u043a \u043f"
            "\u0440\u043e\u0433\u0440\u0430\u043c\u043c\u0435 \u0437\u0430\u043f\u0443\u0441"
            "\u043a\u0430 \u0438 \u043f\u043e\u0432\u0442\u043e\u0440\u0438\u0442\u0435 \u043f"
            "\u043e\u043f\u044b\u0442\u043a\u0443."
        ),
    ),
    "th": (
        (
            "\u0e02\u0e49\u0e2d\u0e1c\u0e34\u0e14\u0e1e\u0e25\u0e32\u0e14: \u0e1e\u0e32\u0e18"
            "\u0e02\u0e2d\u0e07 Claude \u0e44\u0e21\u0e48\u0e44\u0e14\u0e49\u0e0a\u0e35\u0e49"
            "\u0e44\u0e1b\u0e22\u0e31\u0e07\u0e44\u0e1f\u0e25\u0e4c\u0e17\u0e35\u0e48\u0e40\u0e23"
            "\u0e35\u0e22\u0e01\u0e43\u0e0a\u0e49\u0e07\u0e32\u0e19\u0e44\u0e14\u0e49: "
        ),
        (
            "\u0e41\u0e01\u0e49\u0e44\u0e02\u0e1e\u0e32\u0e18\u0e02\u0e2d\u0e07\u0e15\u0e31\u0e27"
            "\u0e40\u0e23\u0e35\u0e22\u0e01\u0e43\u0e0a\u0e49\u0e07\u0e32\u0e19\u0e17\u0e35\u0e48"
            "\u0e15\u0e31\u0e49\u0e07\u0e04\u0e48\u0e32\u0e44\u0e27\u0e49 \u0e41\u0e25\u0e49"
            "\u0e27\u0e25\u0e2d\u0e07\u0e2d\u0e35\u0e01\u0e04\u0e23\u0e31\u0e49\u0e07"
        ),
    ),
    "tr": (
        (
            "Hata: Claude program\u0131n\u0131n yolu \u00e7al\u0131\u015ft\u0131r\u0131labilir bi"
            "r dosyay\u0131 g\u00f6stermiyor: "
        ),
        (
            "Yap\u0131land\u0131r\u0131lm\u0131\u015f ba\u015flat\u0131c\u0131 yolunu d\u00fczelt"
            "ip yeniden deneyin."
        ),
    ),
    "uk": (
        (
            "\u041f\u043e\u043c\u0438\u043b\u043a\u0430: \u0448\u043b\u044f\u0445 \u0434\u043e Cl"
            "aude \u043d\u0435 \u0432\u043a\u0430\u0437\u0443\u0454 \u043d\u0430 \u0432\u0438"
            "\u043a\u043e\u043d\u0443\u0432\u0430\u043d\u0438\u0439 \u0444\u0430\u0439\u043b: "
        ),
        (
            "\u0412\u0438\u043f\u0440\u0430\u0432\u0442\u0435 \u043d\u0430\u043b\u0430\u0448"
            "\u0442\u043e\u0432\u0430\u043d\u0438\u0439 \u0448\u043b\u044f\u0445 \u0434\u043e "
            "\u043f\u0440\u043e\u0433\u0440\u0430\u043c\u0438 \u0437\u0430\u043f\u0443\u0441"
            "\u043a\u0443 \u0442\u0430 \u043f\u043e\u0432\u0442\u043e\u0440\u0456\u0442\u044c "
            "\u0441\u043f\u0440\u043e\u0431\u0443."
        ),
    ),
    "zh-Hans": (
        (
            "\u9519\u8bef\uff1aClaude \u7a0b\u5e8f\u8def\u5f84\u672a\u6307\u5411\u53ef\u6267"
            "\u884c\u6587\u4ef6\uff1a"
        ),
        (
            "\u8bf7\u4fee\u590d\u914d\u7f6e\u7684\u542f\u52a8\u5668\u8def\u5f84\uff0c\u7136\u540e"
            "\u91cd\u8bd5\u3002"
        ),
    ),
    "zh-Hant": (
        (
            "\u932f\u8aa4\uff1aClaude \u7a0b\u5f0f\u8def\u5f91\u672a\u6307\u5411\u53ef\u57f7"
            "\u884c\u6a94\u6848\uff1a"
        ),
        (
            "\u8acb\u4fee\u6b63\u8a2d\u5b9a\u7684\u555f\u52d5\u5668\u8def\u5f91\uff0c\u7136\u5f8c"
            "\u91cd\u8a66\u3002"
        ),
    ),
}


def diagnostic_message(path: str, locale: str = "en") -> str:
    prefix, recovery = DIAGNOSTICS[locale]
    return f"{prefix}{path}\n{recovery}\n"


def write_executable(path: Path, contents: str) -> None:
    path.write_text(contents)
    path.chmod(0o755)


def make_custom_target(root: Path, state: str) -> Path:
    """Create an unavailable custom provider; "missing" leaves nothing on disk."""
    custom = root / "custom-provider"
    if state == "dangling":
        custom.symlink_to(root / "absent-provider")
    elif state == "nonexecutable":
        custom.write_text("#!/bin/sh\nexit 0\n")
        custom.chmod(0o600)
    elif state == "directory":
        custom.mkdir()
    return custom


class CustomExecutableTests(unittest.TestCase):
    def test_unavailable_custom_targets_fail_before_genuine_claude_runs(self) -> None:
        for mode, state in itertools.product(MODE_ENV, STATES):
            with self.subTest(mode=mode, state=state), \
                    tempfile.TemporaryDirectory(prefix="cmux-explicit-provider-") as temporary:
                root = Path(temporary)
                binary = root / "bin"
                binary.mkdir()
                marker = root / "genuine-ran"
                write_executable(binary / "claude", '#!/bin/sh\nprintf ran > "$TEST_MARKER"\n')
                custom = make_custom_target(root, state)

                environment = {
                    "HOME": str(root),
                    "PATH": f"{binary}:/usr/bin:/bin",
                    "TEST_MARKER": str(marker),
                    "CMUX_CUSTOM_CLAUDE_PATH": str(custom),
                    **MODE_ENV[mode],
                }
                if mode == "outside":
                    arguments = ["--version"]
                else:
                    environment["CMUX_SURFACE_ID"] = "33333333-3333-4333-8333-333333333333"
                    environment["CMUX_SOCKET_PATH"] = str(root / "unconnected.sock")
                    arguments = ["--resume", CHECKPOINT]

                result = subprocess.run(
                    [str(WRAPPER), *arguments], env=environment,
                    capture_output=True, text=True, timeout=15, check=False,
                )
                self.assertEqual(result.returncode, 126, result.stdout + result.stderr)
                self.assertFalse(marker.exists(), "must not select a different provider")
                self.assertEqual(
                    result.stderr,
                    diagnostic_message(str(custom)),
                )


    def test_localized_diagnostic_and_locale_precedence(self) -> None:
        locales = [({"LANG": locale}, locale) for locale in DIAGNOSTICS]
        locales.extend([
            ({"LANG": "ja_JP.UTF-8"}, "ja"),
            ({"LANG": "pt_BR.UTF-8"}, "pt-BR"),
            ({"LANG": "zh_CN.UTF-8"}, "zh-Hans"),
            ({"LANG": "zh_TW.UTF-8"}, "zh-Hant"),
            ({"LANG": "zh_HK.UTF-8"}, "zh-Hant"),
            ({"LANG": "no_NO.UTF-8"}, "nb"),
            ({"LANG": "eo.UTF-8"}, "en"),
            ({"LC_MESSAGES": "ja_JP.UTF-8", "LANG": "de_DE.UTF-8"}, "ja"),
            ({"LC_ALL": "C", "LC_MESSAGES": "ja_JP.UTF-8", "LANG": "de_DE.UTF-8"}, "en"),
            ({"LC_ALL": "", "LC_MESSAGES": "", "LANG": "ja_JP.UTF-8"}, "ja"),
        ])
        for mode, (locale_env, expected_locale) in itertools.product(MODE_ENV, locales):
            with self.subTest(mode=mode, locale=locale_env), \
                    tempfile.TemporaryDirectory(prefix="cmux-provider-locale-") as temporary:
                root = Path(temporary)
                # The path must stay literal: neither percent nor backslash escapes
                # in a user-configured path may become printf directives.
                custom = root / "missing-%s-\\c-provider"
                environment = {
                    "HOME": str(root),
                    "PATH": "/usr/bin:/bin",
                    "CMUX_CUSTOM_CLAUDE_PATH": str(custom),
                    **MODE_ENV[mode],
                    **locale_env,
                }
                arguments = ["--version"]
                if mode != "outside":
                    environment["CMUX_SURFACE_ID"] = "33333333-3333-4333-8333-333333333333"
                    environment["CMUX_SOCKET_PATH"] = str(root / "unconnected.sock")
                    arguments = ["--resume", CHECKPOINT]
                result = subprocess.run(
                    [str(WRAPPER), *arguments], env=environment,
                    capture_output=True, text=True, timeout=15, check=False,
                )
                self.assertEqual(result.returncode, 126, result.stdout + result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, diagnostic_message(str(custom), expected_locale))

    def test_resolution_precedence_and_fallback(self) -> None:
        cases = (
            ("missing-capture", None, "missing", True, 0, "path"),
            ("dangling-capture", None, "dangling", True, 0, "path"),
            ("nonexecutable-capture", None, "nonexecutable", True, 0, "path"),
            ("directory-capture", None, "directory", True, 0, "path"),
            ("available-capture", None, "available", True, 0, "captured"),
            ("captured-reentry", None, "reentry", True, 0, "path"),
            ("binding-wins", "available", "available", True, 0, "explicit"),
            ("missing-binding", "missing", "available", True, 126, ""),
            ("blank-setting", "blank", None, True, 0, "path"),
            ("padded-setting", "padded", None, True, 0, "explicit"),
            ("missing-shim", "shim", None, True, 0, "path"),
            ("not-found", None, None, False, 127, ""),
            ("blank-not-found", "blank", None, False, 127, ""),
            ("tilde-not-expanded", "~/missing-claude", None, True, 126, ""),
        )
        for mode, case in itertools.product(MODE_ENV, cases):
            name, custom, captured, path_available, status, output = case
            with self.subTest(mode=mode, case=name), \
                    tempfile.TemporaryDirectory(prefix="cmux-provider-origin-") as temporary:
                root = Path(temporary)
                binary = root / "bin"
                binary.mkdir()
                # A captured path is one-launch metadata, not child configuration.
                script = (
                    '#!/bin/sh\n'
                    '[ "${CMUX_CLAUDE_RESTORE_EXECUTABLE_PATH+x}" ] && exit 88\n'
                    'printf %s '
                )
                if path_available:
                    write_executable(binary / "claude", script + "path\n")
                explicit = root / "explicit-provider"
                capture = root / "captured-provider"
                write_executable(explicit, script + "explicit\n")
                write_executable(capture, script + "captured\n")
                if captured == "reentry":
                    write_executable(capture, f'#!/bin/sh\nexec "{WRAPPER}" "$@"\n')
                custom_values = {
                    "available": str(explicit),
                    "padded": f" \t{explicit} \t",
                    "missing": str(root / "missing-provider"),
                    "blank": " \t ",
                    "shim": str(root / "cmux-cli-shims" / "old" / "claude"),
                }
                environment = {
                    "HOME": str(root),
                    "PATH": f"{binary}:/usr/bin:/bin",
                    **MODE_ENV[mode],
                }
                if custom is not None:
                    environment["CMUX_CUSTOM_CLAUDE_PATH"] = custom_values.get(custom, custom)
                if captured is not None:
                    environment["CMUX_CLAUDE_RESTORE_EXECUTABLE_PATH"] = str(
                        capture if captured in ("available", "reentry")
                        else make_custom_target(root, captured)
                    )
                arguments = ["--version"]
                if mode != "outside":
                    environment["CMUX_SURFACE_ID"] = "33333333-3333-4333-8333-333333333333"
                    environment["CMUX_SOCKET_PATH"] = str(root / "unconnected.sock")
                    arguments = ["--resume", CHECKPOINT]
                result = subprocess.run(
                    [str(WRAPPER), *arguments], env=environment,
                    capture_output=True, text=True, timeout=15, check=False,
                )
                self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                self.assertEqual(result.stdout, output)
                if status == 126:
                    path = environment["CMUX_CUSTOM_CLAUDE_PATH"]
                    self.assertEqual(
                        result.stderr,
                        diagnostic_message(path),
                    )
                elif status == 127:
                    self.assertEqual(result.stderr, "Error: claude not found in PATH\n")


if __name__ == "__main__":
    unittest.main()
