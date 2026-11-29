#!/bin/sh

if [ -d /usr/lib/enigma2/python/Plugins/Extensions/BootLogoSwapper ]; then
echo "> removing package please wait..."
sleep 3s 
rm -rf /usr/lib/enigma2/python/Plugins/Extensions/BootLogoSwapper

echo "*******************************************"
echo "*             Removed Finished            *"
echo "*            Uploaded By Eliesat          *"
echo "*******************************************"
sleep 3s

else

#config
package=bootlogo-swapper
logo=n-openblackhole
version=openblackhole
version2=py2
version3=py3

echo "> Downloading $version bootlogos  please wait ..."
sleep 3s

#download install plugin
if [ ! -d '/usr/lib/enigma2/python/Plugins/Extensions/BootLogoSwapper' ]; then
wget -O /var/volatile/tmp/$package.tar.gz --no-check-certificate https://gitlab.com/eliesat/display/-/raw/main/bootlogo-swapper.tar.gz
tar -xzf /tmp/$package.tar.gz -C /
rm -rf /tmp/$package.tar.gz >/dev/null 2>&1
fi
######################################

#remove bootlogos
rm -rf /usr/lib/enigma2/python/Plugins/Extensions/BootLogoSwapper/bootlogos/*.mvi >/dev/null 2>&1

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

# Check python
pyVersion=$(python -c"from sys import version_info; print(version_info[0])")

#download install bootlogos
if [ "$pyVersion" = 3 ]; then

wget -O /var/volatile/tmp/$logo-$version3.tar.gz --no-check-certificate https://gitlab.com/eliesat/display/-/raw/main/n-image/$logo-$version3.tar.gz
tar -xzf /tmp/$logo-$version3.tar.gz -C /
extract=$?
rm -rf /tmp/$logo-$version3.tar.gz >/dev/null 2>&1

else

wget -O /var/volatile/tmp/$logo-$version2.tar.gz --no-check-certificate https://gitlab.com/eliesat/display/-/raw/main/n-image/$logo-$version2.tar.gz
tar -xzf /tmp/$logo-$version2.tar.gz -C /
extract=$?
rm -rf /tmp/$logo-$version2.tar.gz >/dev/null 2>&1
fi

echo ''
if [ $extract -eq 0 ]; then 
echo "> $version bootlogos installed successfully"
echo "> Uploaded By ElieSat"
sleep 3s
else
echo "> $version bootlogos installation failed"
sleep 3s
fi

######################################
fi
exit 0
