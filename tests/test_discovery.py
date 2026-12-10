from pathlib import Path

from vanta.core.discovery import (
    ApplicationDiscovery,
    _locale_candidates,
    _unescape,
)


def write_desktop(root: Path, name: str, body: str, relative="") -> Path:
    folder = root / relative
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(body.strip() + "\n", encoding="utf-8")
    return path


def entry(name="Editor", **extra):
    fields = {
        "Type": "Application",
        "Name": name,
        "Exec": "/usr/bin/editor",
    }
    fields.update(extra)
    return "[Desktop Entry]\n" + "\n".join(f"{key}={value}" for key, value in fields.items())


def test_discovers_application_entry(tmp_path):
    root = tmp_path / "applications"
    write_desktop(root, "editor.desktop", entry(Icon="accessories-text-editor"))
    apps = ApplicationDiscovery([root], environ={}).discover()
    assert len(apps) == 1
    assert apps[0].name == "Editor"
    assert apps[0].icon == "accessories-text-editor"


def test_desktop_actions_are_read_in_declared_order_and_localized(tmp_path):
    root = tmp_path / "applications"
    body = (
        entry(
            "Firefox",
            Actions="NewWindow;Private;",
        )
        + "\n\n[Desktop Action NewWindow]\n"
        + "Name=New Window\nExec=firefox --new-window\nIcon=window-new\n"
        + "\n[Desktop Action Private]\n"
        + "Name=Private Window\nName[fr]=Fenêtre privée\n"
        + "Exec=firefox --private-window\nTerminal=true\n"
        + "\n[Desktop Action NotListed]\n"
        + "Name=Not Listed\nExec=firefox --not-listed\n"
    )
    write_desktop(root, "firefox.desktop", body)
    apps = ApplicationDiscovery([root], environ={}, language="fr_FR.UTF-8").discover()

    assert len(apps) == 1
    assert [action.action_id for action in apps[0].actions] == ["NewWindow", "Private"]
    assert apps[0].actions[0].name == "New Window"
    assert apps[0].actions[0].icon == "window-new"
    assert apps[0].actions[1].name == "Fenêtre privée"
    assert apps[0].actions[1].terminal is True


def test_hidden_user_entry_masks_system_entry(tmp_path):
    user = tmp_path / "user"
    system = tmp_path / "system"
    write_desktop(user, "browser.desktop", entry("Browser", Hidden="true"))
    write_desktop(system, "browser.desktop", entry("System Browser"))
    apps = ApplicationDiscovery([user, system], environ={}).discover()
    assert apps == []


def test_ignores_nodisplay_and_non_application(tmp_path):
    root = tmp_path / "apps"
    write_desktop(root, "hidden.desktop", entry("Hidden", NoDisplay="true"))
    write_desktop(root, "link.desktop", entry("Link", Type="Link"))
    assert ApplicationDiscovery([root], environ={}).discover() == []


def test_localized_name(tmp_path):
    root = tmp_path / "apps"
    write_desktop(root, "editor.desktop", entry("Editor", **{"Name[fr]": "Éditeur"}))
    apps = ApplicationDiscovery([root], environ={}, language="fr_FR.UTF-8").discover()
    assert apps[0].name == "Éditeur"


def test_onlyshowin_and_notshowin(tmp_path):
    root = tmp_path / "apps"
    write_desktop(root, "allowed.desktop", entry("Allowed", OnlyShowIn="GNOME;"))
    write_desktop(root, "blocked.desktop", entry("Blocked", NotShowIn="GNOME;"))
    apps = ApplicationDiscovery([root], environ={"XDG_CURRENT_DESKTOP": "GNOME"}).discover()
    assert [item.name for item in apps] == ["Allowed"]


def test_nested_desktop_id(tmp_path):
    root = tmp_path / "apps"
    write_desktop(root, "editor.desktop", entry(), relative="Utilities")
    apps = ApplicationDiscovery([root], environ={}).discover()
    assert apps[0].desktop_id == "Utilities-editor.desktop"


def test_missing_tryexec_is_skipped(tmp_path):
    root = tmp_path / "apps"
    write_desktop(
        root, "missing.desktop", entry("Missing", TryExec="vanta-command-that-does-not-exist-123")
    )
    assert ApplicationDiscovery([root], environ={}).discover() == []


def test_dbus_activatable_entry_without_exec_is_discovered(tmp_path):
    root = tmp_path / "apps"
    write_desktop(
        root,
        "dbus.desktop",
        "[Desktop Entry]\nType=Application\nName=DBus App\nDBusActivatable=true",
    )
    apps = ApplicationDiscovery([root], environ={}).discover()
    assert len(apps) == 1
    assert apps[0].dbus_activatable is True
    assert apps[0].exec_line == ""


def test_unescape_obeys_single_pass_rules():
    assert _unescape(r"a\sb") == "a b"
    assert _unescape(r"line\nbreak") == "line\nbreak"
    assert _unescape(r"\\n") == r"\n"
    assert _unescape(r"\;") == ";"
    assert _unescape(r"\unknown") == r"\unknown"


def test_locale_candidates_follow_desktop_spec_order():
    assert _locale_candidates("sr_RS.UTF-8@latin") == (
        "sr_RS@latin",
        "sr_RS",
        "sr@latin",
        "sr",
    )
    assert _locale_candidates("C.UTF-8") == ()


def test_language_list_takes_priority(tmp_path):
    root = tmp_path / "apps"
    write_desktop(
        root,
        "editor.desktop",
        entry(
            "Editor",
            **{"Name[fr]": "Éditeur", "Name[de]": "Bearbeiter"},
        ),
    )
    apps = ApplicationDiscovery(
        [root],
        environ={"LANGUAGE": "de_DE:fr_FR", "LANG": "en_US.UTF-8"},
    ).discover()
    assert apps[0].name == "Bearbeiter"


def test_keywords_support_escaped_semicolons_without_double_unescape(tmp_path):
    root = tmp_path / "apps"
    write_desktop(
        root,
        "editor.desktop",
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Editor\n"
        "Exec=/usr/bin/editor\n"
        "Keywords=web\\;browser;text\\\\editor;\n",
    )
    apps = ApplicationDiscovery([root], environ={}).discover()
    assert apps[0].keywords == ("web;browser", r"text\editor")


def test_escaped_backslash_before_n_is_not_a_newline(tmp_path):
    root = tmp_path / "apps"
    write_desktop(
        root,
        "editor.desktop",
        entry("Editor", Comment=r"a\\nb"),
    )
    apps = ApplicationDiscovery([root], environ={}).discover()
    assert apps[0].comment == r"a\nb"


def test_working_directory_is_read_from_path_key(tmp_path):
    root = tmp_path / "apps"
    write_desktop(root, "editor.desktop", entry("Editor", Path="/opt/editor"))
    apps = ApplicationDiscovery([root], environ={}).discover()
    assert apps[0].working_directory == "/opt/editor"
