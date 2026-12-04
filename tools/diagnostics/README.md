# Online4Tech Diagnostic Pro (O4T)

أداة تشخيص قراءة فقط لأجهزة Enigma2، مبنية على سكربت EmilBox Diagnostic Pro بعد إعادة تسميته وتحسين فحوصاته.

## الأمان
- لا تثبّت أي حزم.
- لا تحذف أو تعدّل ملفات إعدادات.
- لا تنفّذ إصلاحات أو Restart للواجهة أو الرسيفر.
- لا تشغّل `nandtest` ولا أي اختبار كتابة/مسح على MTD/NAND.
- أوامر SMART (عند توفر smartctl) استعلامات صحة وخصائص فقط.
- التقرير يُحفظ في `/tmp/Online4Tech_Diagnostic_Report.txt`.

## التشغيل
```sh
wget -qO /tmp/o4t-diagnostic-pro.sh https://raw.githubusercontent.com/online4tech/Online4Tech-Repository/main/tools/diagnostics/o4t-diagnostic-pro.sh
chmod 755 /tmp/o4t-diagnostic-pro.sh
sh /tmp/o4t-diagnostic-pro.sh
cat /tmp/Online4Tech_Diagnostic_Report.txt
```

يمكن حفظ التقرير على وسيط آخر:
```sh
O4T_REPORT=/media/hdd/Online4Tech_Diagnostic_Report.txt sh /tmp/o4t-diagnostic-pro.sh
```

## حدود الفحص
- متوافق مبدئيًا مع BusyBox `/bin/sh` الشائع في Enigma2؛ يجب التحقق على كل صورة وموديل.
- عدم ظهور مستشعر أو واجهة لا يعني بالضرورة وجود عطل.
- حدود CPU/RAM/التخزين/الحرارة مؤشرات عامة وليست مواصفات معتمدة لكل موديل.
- قيم SNR/AGC/BER خام وقد تختلف دلالتها حسب الدرايفر.
- التقرير تشخيصي ولا يمثل شهادة سلامة للهاردوير.

**Online4Tech — خليك دايمًا أونلاين**  
BY ahmad Rome7
