#!/bin/sh

#check arch armv7l aarch64 mips 7401c0 sh4
arch=$(uname -m)
if [ "$arch" == "mips" ]; then
box=ok
else
echo "> your device is not supported"
sleep 3
exit 1
fi

# Configuration
plugin="neoboot"
version="9.62"
targz_file="$plugin-$version.tar.gz"
package="enigma2-plugin-extensions-neoboot"
temp_dir="/tmp"
url="https://gitlab.com/eliesat/extensions/-/raw/main/neoboot/neoboot-9.62.tar.gz"

# Determine package manager
if command -v dpkg &> /dev/null; then
package_manager="apt"
status_file="/var/lib/dpkg/status"
uninstall_command="apt-get purge --auto-remove -y"
else
package_manager="opkg"
status_file="/var/lib/opkg/status"
uninstall_command="opkg remove --force-depends"
fi

check_and_remove_package() {
if [ -d /usr/lib/enigma2/python/Plugins/Extensions/NeoBoot ]; then
echo "> removing package old version please wait..."
sleep 3
chattr -i /usr/lib/enigma2/python/Plugins/Extensions/NeoBoot/plugin.* > /dev/null 2>&1
chattr -i /usr/lib/enigma2/python/Plugins/Extensions/NeoBoot/plugin.py > /dev/null 2>&1
chattr -i /usr/lib/enigma2/python/Plugins/Extensions/NeoBoot/plugin.python > /dev/null 2>&1
chattr -i /usr/lib/periodon/.activatedmac > /dev/null 2>&1
chattr -i /usr/lib/periodon/.kodn > /dev/null 2>&1
chattr -i /usr/lib/periodon/*.* > /dev/null 2>&1
chattr -i /usr/lib/periodon/.* > /dev/null 2>&1
rm -rf /usr/lib/enigma2/python/Plugins/Extensions/NeoBoot/ > /dev/null 2>&1
chattr -i /usr/lib/periodon/*.* > /dev/null 2>&1
rm -rf /usr/lib/periodon/ 
chattr -i /usr/lib/enigma2/python/Tools/Testinout.* > /dev/null 2>&1
rm -rf /usr/lib/enigma2/python/Tools/Testinout.* > /dev/null 2>&1
sleep 1
rm -rf /usr/lib/enigma2/python/Plugins/Extensions/NeoBoot > /dev/null 2>&1

if grep -q "$package" "$status_file"; then
echo "> Removing existing $package package, please wait..."
$uninstall_command $package
fi
echo "*******************************************"
echo "*             Removed Finished            *"
echo "*            Uploaded By Eliesat          *"
echo "*******************************************"
sleep 3
exit 1
else
echo " " 
fi  }
check_and_remove_package

# Remove unnecessary files and folders
[ -d "/CONTROL" ] && rm -r /CONTROL >/dev/null 2>&1
rm -rf /control /postinst /preinst /prerm /postrm /tmp/*.ipk /tmp/*.tar.gz >/dev/null 2>&1

#download & install package
echo "> Downloading $plugin-$version package  please wait ..."
sleep 3
wget --show-progress -qO $temp_dir/$targz_file --no-check-certificate $url
tar -xzf $temp_dir/$targz_file -C /
extract=$?
rm -rf $temp_dir/$targz_file >/dev/null 2>&1

if [ $extract -eq 0 ]; then
mkdir -p /usr/lib/periodon >/dev/null 2>&1
echo "> $plugin-$version package installed successfully"
sleep 3
echo "> Uploaded By ElieSat"
# Restart Enigma2 service or kill enigma2 based on the system
    if [ -f /etc/apt/apt.conf ]; then
    sleep 2
    systemctl restart enigma2
    else
    sleep 2
    killall -9 enigma2
    fi
else
echo "> $plugin-$version package installation failed"
sleep 3
fi
    