# Pacote Windows

Requisitos de build: Python com `requirements.txt`, PyInstaller e Inno Setup 6.7 ou superior.

```powershell
.\packaging\build_windows.ps1 -Python C:\Python315\python.exe -InnoCompiler 'C:\caminho\Inno Setup 6\ISCC.exe'
```

Saídas:

- `dist/Verso-Setup-1.4.3.exe`: instalador Qt em um único arquivo, por usuário, sem exigir administrador, com atalho e desinstalador.
- `dist/Verso-Windows.zip`: distribuição portátil contendo a pasta Verso inteira.

O pacote inclui somente código, bibliotecas, recursos e licenças. Os dados de contas e preferências nunca entram no instalador. O `AppId` do Inno é estável para permitir atualizações no mesmo destino; a pasta `%LOCALAPPDATA%\Verso` fica preservada.

O build gera primeiro o app em `dist/Verso`, depois o helper privado `build/installer-engine/VersoEngine.exe` e finalmente o instalador de um arquivo com `packaging/Installer.spec`. O helper não contém outro pacote Qt: recebe o runtime já extraído pelo instalador e copia esse conteúdo para `_internal`, excluindo a pasta auxiliar `_installer`. `Verso.exe` mantém seu próprio código Python embutido. Ambos os builds usam o mesmo Python e as mesmas dependências.

O frontend chama o helper com `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS` e os caminhos `/PAYLOADDIR=`, `/APPBINARY=`, `/PROGRESSFILE=`, `/LOG=` e `/DIR=`. O atalho opcional usa `/TASKS=desktopicon` (ou `/TASKS=` vazio). O helper recusa execução sem os parâmetros obrigatórios e grava progresso real em JSON ASCII/UTF-8: `{"progress":0.42,"stage":"installing"}`. O valor `1.0` só é gravado após o sucesso. O frontend mantém o processo vivo durante a cópia e só oferece abrir o app após o helper terminar.

O build local pode usar o compilador portátil em `build-tools/InnoSetup`, ignorado pelo Git. Origem oficial: https://jrsoftware.org/isdl.php. O download usado foi assinado digitalmente por Pyrsys B.V.

## AppImage Linux x86_64

Em Ubuntu 22.04, instale as dependências de sistema indicadas em `.github/workflows/build-linux.yml`, Python 3.12, `requirements.txt` e PyInstaller. Execute `bash packaging/build_linux.sh`. O resultado fica em `dist/Verso-<versão>-x86_64.AppImage`, com SHA-256 ao lado.

O workflow Linux executa testes de MPRIS e integração XDG, compila o AppImage e inicia a interface empacotada com perfil isolado em Xvfb. Builds manuais ficam como artifacts; novas Releases recebem o AppImage automaticamente. A compilação usa somente código, recursos e licenças explicitamente listados no spec, sem contas ou preferências locais.
