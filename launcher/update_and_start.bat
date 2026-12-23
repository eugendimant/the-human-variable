@echo off
title Update the game
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0update_and_start.ps1"
if errorlevel 1 pause
