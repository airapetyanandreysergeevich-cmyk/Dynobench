@echo off
chcp 65001 >nul
echo Склеиваю файлы DynoBench 0.4.0...
copy /b DynoBench-0.4.0.iso.part00+DynoBench-0.4.0.iso.part01+DynoBench-0.4.0.iso.part02+DynoBench-0.4.0.iso.part03+DynoBench-0.4.0.iso.part04+DynoBench-0.4.0.iso.part05+DynoBench-0.4.0.iso.part06+DynoBench-0.4.0.iso.part07+DynoBench-0.4.0.iso.part08+DynoBench-0.4.0.iso.part09+DynoBench-0.4.0.iso.part10+DynoBench-0.4.0.iso.part11+DynoBench-0.4.0.iso.part12+DynoBench-0.4.0.iso.part13+DynoBench-0.4.0.iso.part14+DynoBench-0.4.0.iso.part15+DynoBench-0.4.0.iso.part16 DynoBench-0.4.0.iso >nul
copy /b DynoBench-0.4.0-setup.exe.part0+DynoBench-0.4.0-setup.exe.part1 DynoBench-0.4.0-setup.exe >nul
echo.
echo Контрольные суммы (сравните с SHA256SUMS.txt):
certutil -hashfile DynoBench-0.4.0.iso SHA256
certutil -hashfile DynoBench-0.4.0-setup.exe SHA256
pause
