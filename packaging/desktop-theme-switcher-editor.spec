# Desktop Theme Switcher Editor - personal RPM (Fedora)
# Bundles the project .venv (PySide6) so it does not depend on a distro
# PySide6 package. Build with packaging/build-rpm.sh (requires rpm-build).
#
# NOTE: not built/installed by default. This spec is ready to build:
#   sudo dnf install -y rpm-build
#   ./packaging/build-rpm.sh
#   sudo dnf install ~/rpmbuild-dts/RPMS/*/desktop-theme-switcher-editor-*.rpm

# Default only if build-rpm.sh did not pass --define "dts_srcdir ...".
# (Defining it unconditionally would override the command-line define.)
%{!?dts_srcdir:%global dts_srcdir %{_sourcedir}/theme-editor-src}

Name:           desktop-theme-switcher-editor
Version:        0.1.0
Release:        1%{?dist}
Summary:        GUI editor for Desktop Theme Switcher profiles (KDE Plasma 6)
License:        GPL-3.0-or-later
# Not noarch: the bundled .venv contains x86_64 ELF extensions (PySide6).
AutoReqProv:    no
Requires:       bash

# Bundled venv: disable auto post-processing (strip/debuglink/autorequires)
# which would otherwise choke on prebuilt .venv binaries.
%global __os_install_post %{nil}
# No debuginfo/build-id extraction over the bundled Qt libraries.
%global debug_package %{nil}
%global _build_id_links none
# Fedora 45 defaults to w19.zstdio (ultra compression) - over a 677MB
# bundled .venv that crawls at ~300KB/s. w1 is seconds, slightly larger.
%global _binary_payload w1.zstdio

%description
Desktop Theme Switcher Editor is a KDE-style graphical utility to create,
edit and remove Desktop Theme Switcher profiles stored in
~/.config/desktop-theme-switcher/profiles.json.

It ships with a bundled Python virtual environment (.venv with PySide6)
installed under %{_datadir}/desktop-theme-switcher-editor/.venv and
therefore does not depend on a system PySide6 package. The bundled
interpreter symlinks to the system Python (/usr/bin/python3.15 on
Fedora 45).

%prep
:
# Sources are staged by build-rpm.sh and passed via the dts_srcdir macro.
# Nothing to extract here, so %prep is a no-op.

%build
:
# No build step: Python sources + prebuilt .venv are used as-is.

%install
install -d %{buildroot}%{_datadir}/desktop-theme-switcher-editor
install -d %{buildroot}%{_bindir}
install -d %{buildroot}%{_datadir}/applications

cp -a %{dts_srcdir}/main.py        %{buildroot}%{_datadir}/desktop-theme-switcher-editor/
cp -a %{dts_srcdir}/run.sh         %{buildroot}%{_datadir}/desktop-theme-switcher-editor/
cp -a %{dts_srcdir}/.venv          %{buildroot}%{_datadir}/desktop-theme-switcher-editor/
install -Dm644 %{dts_srcdir}/desktop-theme-switcher-editor.desktop \
    %{buildroot}%{_datadir}/applications/desktop-theme-switcher-editor.desktop

# Stable command in PATH. run.sh resolves its own real directory
# (readlink -f) and then uses .venv/bin/python relative to itself,
# so invoking it from /usr/share/... works regardless of cwd/PATH.
cat > %{buildroot}%{_bindir}/desktop-theme-switcher-editor <<'EOF'
#!/bin/sh
exec /usr/share/desktop-theme-switcher-editor/run.sh "$@"
EOF
chmod 0755 %{buildroot}%{_bindir}/desktop-theme-switcher-editor
chmod 0755 %{buildroot}%{_datadir}/desktop-theme-switcher-editor/run.sh

%files
%{_bindir}/desktop-theme-switcher-editor
%{_datadir}/applications/desktop-theme-switcher-editor.desktop
%{_datadir}/desktop-theme-switcher-editor/

%changelog
* Wed Dec 23 2026 Tae <tae@localhost> - 0.1.0-1
- Initial personal RPM bundling the project .venv (PySide6)
