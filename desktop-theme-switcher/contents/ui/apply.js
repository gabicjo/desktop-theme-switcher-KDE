.pragma library

// Builds shell commands for applying a profile. Each key is independent so new
// fields can be added later without touching the UI.

function shellQuote(s) {
    return "'" + String(s).replace(/'/g, "'\"'\"'") + "'";
}

function fileUrl(path) {
    var p = String(path);
    if (p.indexOf("file://") === 0) return p;
    return "file://" + p;
}

function expandHome(path) {
    var p = String(path || "");
    return p;
}

function pick(profile, keys) {
    for (var i = 0; i < keys.length; i++) {
        var k = keys[i];
        if (profile[k] !== undefined && profile[k] !== null && String(profile[k]).length > 0) {
            return profile[k];
        }
    }
    return "";
}

function stripAnnotation(s) {
    // Older editor versions saved list annotations literally, e.g.
    // "GruvboxColors (esquema de cores atual)" or
    // "breeze-dark (current theme for this Plasma session)".
    // plasma-apply-* cannot find a theme by that string, so strip a
    // trailing parenthetical before applying (any language).
    return String(s || "").trim().replace(/\s*\([^)]*\)\s*$/, "").trim();
}

function normalizeHexColor(s) {
    // Returns "#RRGGBB" (uppercase) or "" if empty/invalid.
    var t = String(s || "").trim();
    if (!t) return "";
    var m = /^#?([0-9a-fA-F]{6})$/.exec(t);
    if (!m) return "";
    return "#" + m[1].toUpperCase();
}

function obsidianCommand(vault, color) {
    // Close Obsidian (if running) -> edit accentColor in
    // <vault>/.obsidian/appearance.json -> reopen only if it was running.
    // (If it was closed, just edit: the next launch loads the new value.
    // Reopening unconditionally was opening Obsidian on every profile
    // switch even when the user had not opened it.)
    //
    // Why close first: a running Obsidian keeps appearance settings in
    // memory and writes them back on exit/settings flush, silently
    // overwriting an external edit (observed: file reverted to a color
    // from neither profile). Editing while closed + reopening (when it
    // was running) makes Obsidian load the new value at startup.
    // accentColorFollowTheme is set to false so an explicitly chosen
    // hex is not ignored in favour of the theme accent.
    // Other keys in appearance.json are preserved. Creates
    // appearance.json (and .obsidian/) if missing; fails if the vault
    // dir does not exist.
    // Args: argv[1]=vault, argv[2]=#RRGGBB
    var code = [
        "import json,sys,pathlib,shutil,subprocess,time,os,signal,glob",
        "v=pathlib.Path(sys.argv[1]).expanduser()",
        "c=sys.argv[2]",
        "if not v.is_dir():",
        "    print('obsidian vault not found: '+str(v), file=sys.stderr); sys.exit(2)",
        "SELF=set()",
        "_p=os.getpid()",
        "while _p>1:",
        "    SELF.add(_p)",
        "    try:",
        "        _pp=[l for l in pathlib.Path('/proc/'+str(_p)+'/status').read_text().splitlines() if l.startswith('PPid:')][0].split()[1]",
        "        _p=int(_pp)",
        "    except Exception:",
        "        break",
        "def flatpak_app():",
        "    f=shutil.which('flatpak')",
        "    if not f: return None,None",
        "    try:",
        "        out=subprocess.run([f,'list','--app','--columns=application'],capture_output=True,text=True,timeout=15).stdout",
        "    except Exception:",
        "        return f,None",
        "    for line in out.splitlines():",
        "        t=line.strip()",
        "        if t and 'obsidian' in t.lower():",
        "            return f,t.split()[0]",
        "    return f,None",
        "def find_launcher():",
        "    exe=shutil.which('obsidian') or shutil.which('Obsidian')",
        "    if exe: return [exe]",
        "    f,app=flatpak_app()",
        "    if app: return [f,'run',app]",
        "    pats=[str(pathlib.Path.home()/'.local/share/applications/*obsidian*.desktop'),'/usr/share/applications/*obsidian*.desktop','/var/lib/flatpak/exports/share/applications/*obsidian*.desktop']",
        "    for pat in pats:",
        "        for df in sorted(glob.glob(pat)):",
        "            try:",
        "                for line in pathlib.Path(df).read_text(errors='ignore').splitlines():",
        "                    if line.startswith('Exec='):",
        "                        parts=[t for t in line[5:].strip().split() if not t.startswith('%') and not t.startswith('@@')]",
        "                        if parts: return parts",
        "            except Exception: pass",
        "    return None",
        "def main_pids():",
        "    pids=[]",
        "    for d in pathlib.Path('/proc').glob('[0-9]*'):",
        "        try:",
        "            pid=int(d.name)",
        "            if pid in SELF: continue",
        "            raw=(d/'cmdline').read_bytes().replace(b'\\x00',b' ').decode(errors='ignore')",
        "            if '--type=' in raw: continue",
        "            parts=raw.split()",
        "            if not parts: continue",
        "            b0=pathlib.Path(parts[0]).name",
        "            cand=b0 in ('obsidian','Obsidian','obsidian.sh')",
        "            if not cand and len(parts)>1 and (b0 in ('sh','bash') or b0.startswith('python')):",
        "                cand=pathlib.Path(parts[1]).name in ('obsidian','Obsidian','obsidian.sh')",
        "            try:",
        "                cand=cand or pathlib.Path(os.readlink(str(d/'exe'))).name in ('obsidian','Obsidian','obsidian.sh')",
        "            except Exception: pass",
        "            if cand: pids.append(pid)",
        "        except Exception: pass",
        "    return pids",
        "def wait_gone(pids,secs=12):",
        "    for _ in range(int(secs*10)):",
        "        alive=[]",
        "        for pid in pids:",
        "            try:",
        "                st=pathlib.Path('/proc/'+str(pid)+'/stat').read_text().split()[2]",
        "                if st!='Z': alive.append(pid)",
        "            except Exception: pass",
        "        if not alive: return []",
        "        time.sleep(0.1)",
        "    return alive",
        "launcher=find_launcher()",
        "was_running=False",
        "flatpak,app=flatpak_app()",
        "if app:",
        "    try:",
        "        ps=subprocess.run([flatpak,'ps','--columns=application'],capture_output=True,text=True,timeout=15).stdout",
        "    except Exception:",
        "        ps=''",
        "    if app in ps.split():",
        "        was_running=True",
        "        print('closing obsidian flatpak '+app)",
        "        try: subprocess.run([flatpak,'kill',app],capture_output=True,text=True,timeout=15)",
        "        except Exception: pass",
        "        for _ in range(120):",
        "            try: ps2=subprocess.run([flatpak,'ps','--columns=application'],capture_output=True,text=True,timeout=15).stdout",
        "            except Exception: ps2=''",
        "            if app not in ps2.split(): break",
        "            time.sleep(0.1)",
        "pids=main_pids()",
        "if pids:",
        "    was_running=True",
        "    print('closing obsidian pids '+','.join(map(str,pids)))",
        "    for pid in pids:",
        "        try: os.kill(pid,signal.SIGTERM)",
        "        except Exception: pass",
        "    alive=wait_gone(pids,12)",
        "    if alive:",
        "        print('force killing obsidian pids '+','.join(map(str,alive)))",
        "        for pid in alive:",
        "            try: os.kill(pid,signal.SIGKILL)",
        "            except Exception: pass",
        "        wait_gone(alive,5)",
        "p=v/'.obsidian'/'appearance.json'",
        "p.parent.mkdir(parents=True, exist_ok=True)",
        "d=json.loads(p.read_text()) if p.exists() else {}",
        "if not isinstance(d, dict): d={}",
        "d['accentColor']=c",
        "d['accentColorFollowTheme']=False",
        "p.write_text(json.dumps(d, indent=2)+'\\n')",
        "print('obsidian accent '+c+' -> '+str(p))",
        "if was_running and launcher:",
        "    try:",
        "        subprocess.Popen(launcher,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,close_fds=True)",
        "        print('obsidian relaunched: '+' '.join(launcher))",
        "    except Exception as e:",
        "        print('could not relaunch obsidian: '+str(e),file=sys.stderr)",
        "elif was_running:",
        "    print('obsidian was running but launcher not found; color set only')",
        "else:",
        "    print('obsidian was not running; not reopening')"
    ].join("\n");
    return "python3 -c " + shellQuote(code) + " " + shellQuote(String(vault)) + " " + shellQuote(color);
}

function vscodeSettingCommand(settingKey, value) {
    // Sets one string setting (e.g. workbench.colorTheme or
    // workbench.iconTheme) in settings.json of the detected VS Code-family
    // editor (VS Code, Code - OSS, Insiders, VSCodium, including Flatpak
    // variants). Uses the first existing settings.json; if none exists,
    // falls back to ~/.config/Code/User/settings.json.
    // Keeps the file's existing formatting (including JSONC comments and
    // trailing commas): only the value is replaced. If the key is missing,
    // it is inserted before the final closing brace. Creates the file if
    // it does not exist. Args: argv[1]=key, argv[2]=value.
    var code = [
        "import json,os,re,sys,pathlib",
        "key=sys.argv[1]",
        "theme=sys.argv[2]",
        "home=pathlib.Path.home()",
        "xdg=pathlib.Path(os.environ.get('XDG_CONFIG_HOME') or (home/'.config'))",
        "cands=[xdg/'Code'/'User'/'settings.json', xdg/'Code - OSS'/'User'/'settings.json', xdg/'Code - Insiders'/'User'/'settings.json', xdg/'VSCodium'/'User'/'settings.json', home/'.var/app/com.visualstudio.code/config/Code/User/settings.json', home/'.var/app/com.visualstudio.code-oss/config/Code - OSS/User/settings.json', home/'.var/app/com.visualstudio.code-insiders/config/Code - Insiders/User/settings.json', home/'.var/app/com.vscodium.codium/config/VSCodium/User/settings.json']",
        "p=next((c for c in cands if c.is_file()), cands[0])",
        "try:",
        "    txt=p.read_text() if p.exists() else ''",
        "except Exception as e:",
        "    print('cannot read '+str(p)+': '+str(e), file=sys.stderr); sys.exit(2)",
        "pat=re.compile(r'(\"'+re.escape(key)+r'\"\\s*:\\s*)\"(?:[^\"\\\\]|\\\\.)*\"')",
        "if pat.search(txt):",
        "    txt=pat.sub(lambda m: m.group(1)+json.dumps(theme), txt, count=1)",
        "else:",
        "    body=txt.rstrip()",
        "    entry='  '+json.dumps(key)+': '+json.dumps(theme)",
        "    if not body:",
        "        txt='{\\n'+entry+'\\n}\\n'",
        "    else:",
        "        idx=body.rfind('}')",
        "        if idx<0:",
        "            print('settings.json has no closing brace', file=sys.stderr); sys.exit(2)",
        "        head=body[:idx].rstrip()",
        "        if not head.endswith('{') and not head.endswith(','):",
        "            head+=','",
        "        txt=head+'\\n'+entry+'\\n'+body[idx:]+'\\n'",
        "p.parent.mkdir(parents=True, exist_ok=True)",
        "p.write_text(txt)",
        "print('vscode '+key+': '+theme+' -> '+str(p))"
    ].join("\n");
    return "python3 -c " + shellQuote(code) + " " + shellQuote(String(settingKey)) + " " + shellQuote(String(value));
}

function vscodeThemeCommand(theme) {
    return vscodeSettingCommand("workbench.colorTheme", theme);
}

function vscodeIconThemeCommand(theme) {
    return vscodeSettingCommand("workbench.iconTheme", theme);
}

function konsoleColorSchemeCommand(scheme) {
    // Sets ColorScheme in [Appearance] of the Konsole default profile, as
    // declared by DefaultProfile in ~/.config/konsolerc.
    // Refuses schemes without a matching .colorscheme file. Keeps all other
    // lines untouched; adds [Appearance]/ColorScheme if missing.
    // Args: argv[1]=scheme name (file stem).
    var code = [
        "import re,sys,pathlib",
        "scheme=sys.argv[1]",
        "d=pathlib.Path.home()/'.local/share/konsole'",
        "if not (d/(scheme+'.colorscheme')).is_file():",
        "    print('konsole scheme not found: '+scheme, file=sys.stderr); sys.exit(2)",
        "rc=pathlib.Path.home()/'.config'/'konsolerc'",
        "name=''",
        "if rc.is_file():",
        "    sec=None",
        "    for l in rc.read_text(errors='ignore').splitlines():",
        "        s=l.strip()",
        "        if s.startswith('[') and s.endswith(']'):",
        "            sec=s[1:-1]; continue",
        "        if sec=='Desktop Entry' and re.match(r'DefaultProfile\\s*=', s):",
        "            name=s.split('=',1)[1].strip(); break",
        "if not name:",
        "    print('konsole default profile not set (DefaultProfile in ~/.config/konsolerc)', file=sys.stderr); sys.exit(2)",
        "prof=pathlib.Path(name).expanduser() if name.startswith(('/', '~')) else d/name",
        "if not prof.is_file():",
        "    print('konsole profile not found: '+str(prof), file=sys.stderr); sys.exit(2)",
        "lines=prof.read_text().splitlines()",
        "sec=None; done=False; app_idx=-1",
        "for i,l in enumerate(lines):",
        "    s=l.strip()",
        "    if s.startswith('[') and s.endswith(']'):",
        "        sec=s[1:-1]",
        "        if sec=='Appearance' and app_idx<0: app_idx=i",
        "        continue",
        "    if sec=='Appearance' and re.match(r'\\s*ColorScheme\\s*=',l):",
        "        lines[i]='ColorScheme='+scheme; done=True; break",
        "if not done:",
        "    if app_idx>=0: lines.insert(app_idx+1,'ColorScheme='+scheme)",
        "    else: lines+=['[Appearance]','ColorScheme='+scheme]",
        "prof.write_text('\\n'.join(lines)+'\\n')",
        "print('konsole color scheme: '+scheme+' -> '+str(prof))"
    ].join("\n");
    return "python3 -c " + shellQuote(code) + " " + shellQuote(String(scheme));
}

function spicetifyThemeCommand(theme) {
    // Sets color_scheme and applies it with spicetify. Refuses themes outside
    // the installed color scheme list. Args: argv[1]=theme name.
    var code = [
        "import os,shutil,sys,pathlib,subprocess",
        "theme=sys.argv[1]",
        "valid=['blue-dark','blue-light','gray-dark','gray-light','green-dark','green-light','orange-dark','orange-light','purple-dark','purple-light','red-dark','red-light','rose-pine','rose-pine-moon','rose-pine-dawn','tokyo-night']",
        "if theme not in valid:",
        "    print('spicetify theme not available: '+theme, file=sys.stderr); sys.exit(2)",
        "exe=shutil.which('spicetify')",
        "if not exe:",
        "    p=pathlib.Path.home()/'.spicetify'/'spicetify'",
        "    if p.is_file() and os.access(str(p), os.X_OK): exe=str(p)",
        "if not exe:",
        "    print('spicetify not found', file=sys.stderr); sys.exit(2)",
        "r=subprocess.run([exe,'config','color_scheme',theme])",
        "if r.returncode!=0: sys.exit(r.returncode)",
        "sys.exit(subprocess.run([exe,'apply']).returncode)"
    ].join("\n");
    return "python3 -c " + shellQuote(code) + " " + shellQuote(String(theme));
}

function gvariantString(s) {
    // Format a string as GVariant text for gdbus: single-quoted with escapes.
    // Function replacers return the literal text (no "$" / backslash rules).
    var t = String(s);
    t = t.replace(/\\/g, function(m) { return "\\\\"; });
    t = t.replace(/'/g, function(m) { return "\\'"; });
    t = t.replace(/\n/g, function(m) { return "\\n"; });
    t = t.replace(/\r/g, function(m) { return "\\r"; });
    return "'" + t + "'";
}

function qdbusCall(service, path, ifaceMethod, args) {
    // Try qdbus6/qdbus/qdbus-qt6, then gdbus. Args are passed as separate shell args.
    var argStr = "";
    var gdbusArgs = "";
    if (args && args.length) {
        for (var i = 0; i < args.length; i++) {
            argStr += " " + shellQuote(args[i]);
            gdbusArgs += " " + shellQuote(gvariantString(args[i]));
        }
    }
    // gdbus needs method as "interface.method"
    var gdbus = "gdbus call --session --dest " + shellQuote(service) +
        " --object-path " + shellQuote(path) +
        " --method " + shellQuote(ifaceMethod) + gdbusArgs;
    // Use if/elif: chained "A && a || B && b" would run extra branches.
    return "(if command -v qdbus6 >/dev/null 2>&1; then qdbus6 " + shellQuote(service) + " " + shellQuote(path) + " " + shellQuote(ifaceMethod) + argStr +
        "; elif command -v qdbus >/dev/null 2>&1; then qdbus " + shellQuote(service) + " " + shellQuote(path) + " " + shellQuote(ifaceMethod) + argStr +
        "; elif command -v qdbus-qt6 >/dev/null 2>&1; then qdbus-qt6 " + shellQuote(service) + " " + shellQuote(path) + " " + shellQuote(ifaceMethod) + argStr +
        "; elif command -v gdbus >/dev/null 2>&1; then " + gdbus +
        "; else echo 'no dbus tool found (qdbus6/qdbus/qdbus-qt6/gdbus)' >&2; exit 127; fi)";
}

function wallpaperScript(imagePath) {
    var p = String(imagePath);
    var url = fileUrl(p);
    // Apply to all desktops on all screens/activities via Plasma scripting.
    var script =
        "var all = desktops();" +
        "for (var i = 0; i < all.length; i++) {" +
        "  var d = all[i];" +
        "  d.wallpaperPlugin = 'org.kde.image';" +
        "  d.currentConfigGroup = Array('Wallpaper','org.kde.image','General');" +
        "  d.writeConfig('Image', " + JSON.stringify(url) + ");" +
        "  d.writeConfig('FillMode', 2);" +
        "}";
    // Prefer plasma-apply-wallpaperimage (Plasma 6). Also try scripting API to
    // cover all screens/activities when a dbus tool is available.
    var apply = "plasma-apply-wallpaperimage " + shellQuote(p);
    var scriptCall = qdbusCall("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", [script]);
    return apply + " ; " + scriptCall + " || true";
}

function kwrite(file, groups, key, value) {
    var groupArgs = "";
    for (var i = 0; i < groups.length; i++) groupArgs += " --group " + shellQuote(groups[i]);
    var args = " --file " + shellQuote(file) + groupArgs + " --key " + shellQuote(key) + " " + shellQuote(value);
    // Use if/elif: chained "A && a || B && b" would run extra branches.
    return "(if command -v kwriteconfig6 >/dev/null 2>&1; then kwriteconfig6" + args +
        "; elif command -v kwriteconfig5 >/dev/null 2>&1; then kwriteconfig5" + args +
        "; else echo 'kwriteconfig6/kwriteconfig5 not found' >&2; exit 127; fi)";
}

function dbusSignal(path, iface, signal, args) {
    // dbus-send is available on this system; gdbus emit as fallback.
    var dbus = "dbus-send --session --type=signal " + shellQuote(path) + " " + shellQuote(iface + "." + signal);
    var gdbus = "gdbus emit --session --object-path " + shellQuote(path) + " --signal " + shellQuote(iface + "." + signal);
    if (args && args.length) {
        for (var i = 0; i < args.length; i++) {
            dbus += " " + args[i]; // already formatted like int32:3
            gdbus += " " + args[i].replace(/^int32:/, ""); // gdbus emit takes plain values
        }
    }
    // Use if/elif so only one tool runs (chained && / || runs extra branches).
    return "(if command -v dbus-send >/dev/null 2>&1; then " + dbus +
        "; elif command -v gdbus >/dev/null 2>&1; then " + gdbus +
        "; else true; fi)";
}

function defaultProfiles() {
    // Starter profiles that only use themes shipped with Plasma 6, so a
    // fresh install can apply something useful before editing the config.
    return [
        {
            name: "Breeze Dark",
            colorScheme: "BreezeDark",
            iconTheme: "breeze-dark",
            applicationStyle: "Breeze",
            plasmaStyle: "breeze-dark",
            windowDecoration: "org.kde.breeze"
        },
        {
            name: "Breeze Light",
            colorScheme: "BreezeLight",
            iconTheme: "breeze",
            applicationStyle: "Breeze",
            plasmaStyle: "breeze",
            windowDecoration: "org.kde.breeze"
        }
    ];
}

function commandsForProfile(profile) {
    var cmds = [];
    if (!profile || typeof profile !== "object") return cmds;

    var wallpaper = pick(profile, ["wallpaper", "wallpaperPath"]);
    var colorScheme = stripAnnotation(pick(profile, ["colorScheme"]));
    var iconTheme = pick(profile, ["iconTheme", "icons"]);
    var applicationStyle = pick(profile, ["applicationStyle", "widgetStyle"]);
    var plasmaStyle = stripAnnotation(pick(profile, ["plasmaStyle"]));
    var windowDecoration = pick(profile, ["windowDecoration"]);
    var vscodeColorTheme = pick(profile, ["vscodeColorTheme"]);
    var vscodeIconTheme = pick(profile, ["vscodeIconTheme"]);
    var konsoleColorScheme = pick(profile, ["konsoleColorScheme"]);
    var spicetifyColorScheme = pick(profile, ["spicetifyColorScheme"]);
    var obsidianVault = pick(profile, ["obsidianVault"]);
    var obsidianAccentColor = normalizeHexColor(pick(profile, ["obsidianAccentColor"]));

    if (wallpaper) {
        var wp = String(wallpaper);
        cmds.push({
            key: "wallpaper-desktop",
            cmd: wallpaperScript(wp)
        });
        cmds.push({
            key: "wallpaper-lockscreen",
            cmd: kwrite("kscreenlockerrc", ["Greeter", "Wallpaper", "org.kde.image", "General"], "Image", fileUrl(wp))
        });
    }

    if (colorScheme) {
        cmds.push({
            key: "colorScheme",
            cmd: "plasma-apply-colorscheme " + shellQuote(colorScheme)
        });
    }

    if (iconTheme) {
        // Write config + try plasma-changeicons (if present) + notify KDE.
        var iconCmd = kwrite("kdeglobals", ["Icons"], "Theme", iconTheme);
        iconCmd += " && (command -v plasma-changeicons >/dev/null 2>&1 && plasma-changeicons " + shellQuote(iconTheme) + " || true)";
        iconCmd += " ; " + dbusSignal("/KGlobalSettings", "org.kde.KGlobalSettings", "notifyChange", ["int32:3", "int32:0"]);
        // Also refresh icon caches for KDE 6 where needed
        iconCmd += " ; " + dbusSignal("/KIconLoader", "org.kde.KIconLoader", "iconChanged", ["int32:0"]);
        cmds.push({
            key: "iconTheme",
            cmd: iconCmd
        });
    }

    if (applicationStyle) {
        var styleCmd = kwrite("kdeglobals", ["KDE"], "widgetStyle", applicationStyle);
        // notify for style change (ChangeType::StyleChanged = 2) and settings changed (0)
        styleCmd += " ; " + dbusSignal("/KGlobalSettings", "org.kde.KGlobalSettings", "notifyChange", ["int32:2", "int32:0"]);
        styleCmd += " ; " + dbusSignal("/KGlobalSettings", "org.kde.KGlobalSettings", "notifyChange", ["int32:0", "int32:0"]);
        cmds.push({
            key: "applicationStyle",
            cmd: styleCmd
        });
    }

    if (plasmaStyle) {
        cmds.push({
            key: "plasmaStyle",
            cmd: "plasma-apply-desktoptheme " + shellQuote(plasmaStyle)
        });
    }

    if (windowDecoration) {
        var deco = String(windowDecoration);
        var decoCmd;
        if (deco.indexOf("org.kde.") === 0) {
            // library is the decoration id (e.g. org.kde.breeze); theme left as default.
            decoCmd = kwrite("kwinrc", ["org.kde.kdecoration2"], "library", deco);
        } else {
            // Aurorae theme name: uses the generic aurorae library + theme name.
            decoCmd = kwrite("kwinrc", ["org.kde.kdecoration2"], "library", "org.kde.kwin.aurorae");
            decoCmd += " && " + kwrite("kwinrc", ["org.kde.kdecoration2"], "theme", deco);
        }
        decoCmd += " ; " + qdbusCall("org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure", []);
        cmds.push({
            key: "windowDecoration",
            cmd: decoCmd
        });
    }

    if (vscodeColorTheme) {
        cmds.push({
            key: "vscodeTheme",
            cmd: vscodeThemeCommand(vscodeColorTheme)
        });
    }

    if (vscodeIconTheme) {
        cmds.push({
            key: "vscodeIconTheme",
            cmd: vscodeIconThemeCommand(vscodeIconTheme)
        });
    }

    if (konsoleColorScheme) {
        cmds.push({
            key: "konsoleColorScheme",
            cmd: konsoleColorSchemeCommand(konsoleColorScheme)
        });
    }

    if (spicetifyColorScheme) {
        cmds.push({
            key: "spicetifyTheme",
            cmd: spicetifyThemeCommand(spicetifyColorScheme)
        });
    }

    if (obsidianVault && obsidianAccentColor) {
        cmds.push({
            key: "obsidianAccent",
            cmd: obsidianCommand(obsidianVault, obsidianAccentColor)
        });
    }

    // Future fields (cursorTheme, lookAndFeel, kvantum, gtkTheme, etc.) can be
    // added here as additional independent handlers.
    return cmds;
}
