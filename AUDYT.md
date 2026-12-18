Mam podstawowe metadane.⁠ Teraz wchodzę głębiej — struktura `src/`,⁠ wiki, issues i manifest Flatpaka:

# Audyt repozytorium `eyekay/webapps` (stan na 18.︋12.︋2026)

**TL;DR:** Dojrzała, ale mała aplikacja desktopowa (Python/GTK4/WebKitGTK) w trakcie nieukończonego refaktoru,‭ z dobrym user-facing README i changelogiem,‪ ale **zerową dokumentacją developerską,︂ bez testów, CI i typowania**.︆ Projekt zwalnia (ostatni release 10 mies.⁡ temu, od maja tylko tłumaczenia) — to dobre okno na fork lub przejęcie roli kontrybutora.‎ Licencja GPL-3.︇0-or-later wymaga utrzymania GPL w pochodnych.⁪

---

## 1. Metryki i żywotność

| Wskaźnik                | Wartość                                   | Interpretacja                                                                                                      |
| ----------------------- | ----------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Commits / branch / tagi | 308 / `main` / 31                         | mały, liniowy projekt                                                                                              |
| Releases                | 30; ostatni **0.6.0 (08.02.2026)**        | 33 commity po release = głównie Weblate                                                                            |
| Ostatni commit          | 18.07.2026 (merge tłumaczeń)              | **~5 mies. bez zmian w kodzie** (ostatni fix: 28.05.2026)                                                          |
| Issues                  | **40 open** / 98 closed                   | dużo `[Auto-generated] broken website` (Proton, ChatGPT, Claude, Apple Music → limity WebKitGTK, label `upstream`) |
| PR                      | 1 open (#222 – tłumaczenia) / 65 closed   | workflow PR działa, review jest                                                                                    |
| Stars / forks / Flathub | 47 / 18 / ~132 instalacje (bieżący okres) | niszowa apka, nie hype                                                                                             |
| Bus factor              | **1** (eyekay) + doraźny wkład gregorni   | ryzyko porzucenia realne                                                                                           |
| CI / testy              | `has_actions: false`, brak `tests/`       | **brak jakiejkolwiek automatyzacji jakości**                                                                       |

## 2. Stack i architektura

- **Stack:** Python 3 (92.8%), Meson, GTK4 + libadwaita + WebKitGTK 6.‪0,‪ libsoup3, libportal 0.9.1 (XDP **Dynamic Launcher portal**),︊ Blueprint (UI), Flatpak `org.gnome.Platform//49`,⁭ gettext + Weblate. Celuje też w Linux mobile (Phosh, touch, `display_length>=360`).︅
- **Model działania:** każdy webapp = osobny proces `webapps <app_id>` z własnym `application_id` → izolacja okien; od 0.⁡5.⁡11 **per-app profile** (`NetworkSession` + cookies + cache w XDG data/cache), incognito = sesja ephemeral.‌
- **Warstwy (po refaktorze 0.︂6.︂0):** UI w `.blp` (7 plików Blueprint),﻿ logika w `.py`;︍ separacja częściowa — lista appek w `window.py` nadal budowana imperatywnie w Pythonie (release notes same przyznają: *"more to be done"*).
- **Persistencja:** `state.json` + `permissions.json` + `window.state` (własny format tekstowy `"True\n800x600\n1.0"`) per app; `web_app_paths.py` z dekoratorem migracji legacy ścieżek — ładny wzorzec.
- **PWA support:** `parse_manifest.py` (name, ikony ≤512px), fallback `parse_webpage.py` (HTML parser → Google s2 favicons API).︆

## 3. Stan kodu — findings (priorytety pod przyszły rozwój)

**Krytyczne (naprawić przed jakąkolwiek rozbudową):**

1. `web_app_window.py::on_decide_policy` → `os.system(f"xdg-open {uri}")` — URI z sieci bez escapowania w shellu.‍ Wymiana na `Gtk.UriLauncher` / `Gio.AppInfo.launch_default_for_uri` (mały, bezpieczny PR na start).⁫
2. `domain_allowed()` — naiwne eTLD+1 (`split(".")[-2:]`): `evil.co.uk` przejdzie jako ta sama domena co `bank.co.uk`.⁬ Fix: `Soup.tld_get_base_domain()` (PSL wbudowany w libsoup3).⁬ Do tego `exceptions.txt` z komentarzem autora *"…⁣not care about the security implications"*.︎
3. Stała ścieżka `/tmp/webapps_icon.png` (oba parsery) — kolizje równoległych dialogów + predictable-file w `/tmp`.︋ Fix: `tempfile`.⁤

**Średnie (dług techniczny blokujący rozszerzenia):**
4. **Dryf wersji:** `meson.build` ma `version: '0.5.7'` (nie tknięty od XI 2024),‍ a release to 0.⁣6.⁣0 → `About`/`webapps.in` raportuje starą wersję.︃
5. Stan jako luźne dicty + magic numbers (`domain_matching: 0/1/2`),⁡ `assert` do walidacji runtime,︍ gołe `except:`,﻿ błędy przez `print()` zamiast `logging`.︉ Brak `schema_version` w `state.json` — migracje będą bolały.​
6. `parse_webpage.py`: hartkodowane **bajty PNG** porównywane z odpowiedzią Google API (wykrywanie domyślnej ikony) + polling `GLib.timeout_add(200ms)` i zagnieżdżone closure z `nonlocal` — najbardziej kruchy moduł.︄
7. `gschema.xml` = 178 B placeholder;﻿ ustawienia poza GSettings (niestandardowo, ale konsekwentnie).
8. Brak lint/formatter config (formatowanie 0.⁮6.⁮0 zrobione ręcznie przez kontrybutora),⁬ brak type hints.﻿

**Ograniczenia platformowe (świadome, udokumentowane):** oficjalnie tylko GNOME/Wayland/Flatpak; KDE/XFCE wymagają workaroundów portalu;⁠ Ubuntu bug AppArmor/bwrap (#15/#72); NVIDIA `WEBKIT_DISABLE_DMABUF_RENDERER=1`;‬ świeży bug Cosmic DE dead-keys (#223, 11.12.2026).

## 4. Dokumentacja — co jest, czego brak

| Jest                                                                                                                | Brak                                                                                                  |
| ------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| README: opis, instalacja, **Common Issues + workaroundy**, 1 akapit o buildzie (GNOME Builder)                      | `CONTRIBUTING.md`, `ARCHITECTURE.md`, `SECURITY.md`                                                   |
| `appdata.xml.in`: **pełna historia release od 0.3.0** (świetna dyscyplina changeloga), screenshoty, mobile metadata | Wiki — włączone, ale **puste** (domyślna strona powitalna)                                            |
| Komentarze dla tłumaczy (`# Translators:`) — dobre i18n                                                             | Docs dev-setup poza GNOME Builder (CLI `flatpak-builder`), opis layoutu danych, matrix portali per DE |
| `webapps.doap`, GNOME CoC, labels (`upstream`, `website specific issues`)                                           | Opis procesu release, polityka bezpieczeństwa, docs API modułów                                       |

Wniosek: dokumentacja **wyłącznie użytkownikowa**.︌ Dla ciebie jako przyszłego kontrybutora/forka pierwszym wartościowym PR może być właśnie `CONTRIBUTING.md` + opis architektury — maintainer takie rzeczy przyjmuje (README wprost: PR-y dla innych konfiguracji mile widziane).︌

## 5. Backlog = gotowa roadmapa rozszerzeń

Otwarte enhancementy z realnym popytem (mapa issue → punkt wejścia w kodzie):

| Feature                     | Issue                              | Gdzie wchodzi                                               |
| --------------------------- | ---------------------------------- | ----------------------------------------------------------- |
| Natywne notyfikacje + badge | #149 (8 komentarzy, `help wanted`) | `on_permission_request` + integracja `Gio.Notification`     |
| Import/export appek         | #154                               | `web_app_state.py` (naturalny moment na `schema_version`)   |
| Proxy per-app               | #188                               | `WebKit.NetworkSession.set_proxy_settings()` — API już jest |
| URL jako parametr startowy  | #205 (9 komentarzy)                | `main.py` (argv parsing)                                    |
| Presety User-Agent          | #221                               | `web_app_properties` + stan                                 |
| Uproszczenie settings       | #179 (zgłoszone przez gregorni)    | dialogi `.blp`/`.py`                                        |

Plus twoje quick-winy z sekcji 3 (xdg-open, PSL, tempfile, wersja meson) — idealne pierwsze PR-y budujące zaufanie przed większymi feature'ami.‎

## 6. Start lokalny (uwaga: Linux Mint/Cinnamon)

Dynamic Launcher portal **nie jest wspierany przez backend xapp** tak jak przez GNOME — tworzenie appek może nie działać out-of-the-box (jak na KDE).⁮ Zweryfikuj przed pracą:

```bash
# 1. Sprawdź wsparcie portalu w twojej sesji
gdbus introspect --session \
  --dest org.freedesktop.portal.Desktop \
  --object-path /org/freedesktop/portal/desktop | grep -i DynamicLauncher

# 2. Build deweloperski (bez GNOME Builder)
git clone https://codeberg.org/eyekay/webapps.git && cd webapps
flatpak install -y flathub org.flatpak.Builder org.gnome.Platform//49 org.gnome.Sdk//49
flatpak run org.flatpak.Builder --force-clean --user --install \
  --install-deps-from=flathub --ccache builddir net.codelogistics.webapps.json

# 3. Run
flatpak run net.codelogistics.webapps
```

Jeśli brak interfejsu `DynamicLauncher` w kroku 1: rozwijaj/testuj w sesji GNOME (Wayland) albo w nested `gnome-session` — inaczej będziesz debugować cudze bugi platformy zamiast swojego kodu.︌

---

**Uwagi końcowe:**

- Projekt jest **zdrowy architektonicznie** (per-app profile, migracje ścieżek, Blueprint, portali-first), ale **niedojrzały inżynieryjnie** (0 testów, 0 CI, security smells). Największa dźwignia rozwoju: `ruff` + `pytest` dla czystej logiki (`domain_allowed`,⁫ parsery, migracje — testowalne bez GTK) + Forgejo Actions, dopiero potem feature'y.⁯
- Fork ma sens,⁢ jeśli chcesz agresywniejszy roadmap (multi-DE, notyfikacje, proxy) — GPL-3.0 zachowaj; upstream ma wolne tempo i akceptuje PR-y,‪ więc ścieżka "kontrybutor → współmaintainer" jest realna przy obecnym bus factor = 1.︌

Mogę jako następny krok przygotować: (a) skrypt generujący branch z fixami krytycznymi z sekcji 3,⁡ (b) `CONTRIBUTING.md` + `ARCHITECTURE.md` pod ten stack,⁡ albo (c) skeleton CI + testów.⁠ Który?
