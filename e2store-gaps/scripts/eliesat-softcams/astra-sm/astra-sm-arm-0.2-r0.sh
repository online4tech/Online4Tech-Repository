#!/bin/sh

#config
plugin=astra-sm
version=0.2-r0
url=https://gitlab.com/eliesat/softcams/-/raw/main/astra-sm/astra-sm-0.2.tar.gz
url1=https://gitlab.com/eliesat/softcams/-/raw/main/astra-sm/
ipk=astra-sm.ipk
package=/var/volatile/tmp/$plugin-$version.tar.gz
status='/var/lib/opkg/status'
install="opkg install --force-reinstall"

#remove unnecessary files and folders
if [  -d "/CONTROL" ]; then
rm -r  /CONTROL >/dev/null 2>&1
fi
rm -rf /control >/dev/null 2>&1
rm -rf /postinst >/dev/null 2>&1
rm -rf /preinst >/dev/null 2>&1
rm -rf /prerm >/dev/null 2>&1
rm -rf /postrm >/dev/null 2>&1
rm -rf /tmp/*.ipk >/dev/null 2>&1
rm -rf /tmp/*.tar.gz >/dev/null 2>&1


#download & install
echo "> Downloading $plugin-$version package  please wait ..."
sleep 3s

opkg install $plugin
if grep -q $plugin $status; then
echo "> $ipk installed successfully"
sleep 3s
else
cd /tmp
set -e
wget --show-progress -q "$url1/$ipk"
$install $ipk
set +e
cd ..
wait
rm -f /tmp/$ipk >/dev/null 2>&1
fi

wget --show-progress -qO $package --no-check-certificate $url
tar -xzf $package -C /
extract=$?
rm -rf package >/dev/null 2>&1

arch=$(uname -m)
case $arch in
aarch64)
wget --show-progress -qO /etc/astra/scripts/abertis https://gitlab.com/eliesat/softcams/-/raw/main/astra-sm/aarch/abertis
;;
mips)
wget --show-progress -qO /etc/astra/scripts/abertis https://gitlab.com/eliesat/softcams/-/raw/main/astra-sm/mips/abertis
;;
sh4)
wget --show-progress -qO /etc/astra/scripts/abertis https://gitlab.com/eliesat/softcams/-/raw/main/astra-sm/sh4/abertis
;;
*) echo
esac


echo ''
if [ $extract -eq 0 ]; then
echo "> $plugin-$version package installed successfully"
echo "> Uploaded By ElieSat"
sleep 3s
echo "> your device may reboot now please wait..."
sleep 3s

else

echo "> $plugin-$version package installation failed"
sleep 3s
fi



