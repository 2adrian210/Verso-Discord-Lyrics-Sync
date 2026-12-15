<p align="center">
  <img src="assets/verso-app.svg" width="80" alt="Verso">
</p>

# Verso — Discord Lyrics Sync

A letra da sua música, no seu status do Discord.

O Verso acompanha o que você está ouvindo no Windows ou Linux e sincroniza as letras com o Discord. Uma interface com wallpaper, controles em Liquid Glass e animações que acompanham seus movimentos.

**[Baixar nas Releases](https://github.com/2adrian210/Verso-Discord-Lyrics-Sync/releases/latest)** · [Discord](https://discord.gg/4X8MpAveNM) · [GitHub](https://github.com/2adrian210)

## Sua música no Discord

- Letras sincronizadas com a reprodução e ajuste de tempo em milissegundos.
- Emojis do Discord e emojis comuns antes da letra.
- Textos personalizáveis para pausas e trechos sem letra, com opção de desativar cada um.
- Múltiplas contas salvas e troca de conta pelo app.
- Avatares em alta resolução, GIFs e molduras da conta conectada.
- Letras em cache para músicas já encontradas.

## Uma interface que se move com você

Janelas flutuantes, vidro com refração, reflexos e um cursor de vidro. Os painéis esticam ao arrastar e voltam ao lugar com movimento de gelatina; cliques criam ondas pela interface.

- Wallpaper personalizável e relógio com efeito de vidro.
- Letras claras, escuras ou automáticas pelo wallpaper.
- Controles de intensidade para ondas, esticamento e reflexos.
- Modo leve e opções para desativar os efeitos.
- Controles de reprodução e funcionamento na bandeja do sistema.

## Downloads

Os instaladores e as atualizações ficam nas **[Releases](https://github.com/2adrian210/Verso-Discord-Lyrics-Sync/releases)**. Este repositório reúne o código-fonte do projeto.

## Linux

Baixe o arquivo **AppImage x86_64** nas Releases, marque como executável e abra:

```sh
chmod +x Verso-*-x86_64.AppImage
./Verso-*-x86_64.AppImage
```

Requer uma distribuição com glibc 2.35 ou superior (Ubuntu 22.04 ou equivalente), sessão gráfica e player com MPRIS habilitado, como Spotify ou VLC. As contas são protegidas pelo chaveiro Secret Service do desktop, que deve estar disponível e desbloqueado. Contas salvas no Windows precisam ser conectadas novamente no Linux. Dados ficam em `~/.local/share/verso`, respeitando `XDG_DATA_HOME`.

A revisão Linux **1.4.3-2** faz extração automática quando FUSE está indisponível e isola o Qt do app das configurações de KDE/qt6ct. Em caso de falha do driver gráfico, use `./Verso-1.4.3-2-x86_64.AppImage --safe-mode`. O diagnóstico de inicialização fica em `~/.local/state/verso/startup.log` (ou `XDG_STATE_HOME/verso/startup.log`). A disponibilidade da bandeja e do vidro depende do desktop, compositor e driver gráfico. O app mantém uma janela acessível quando não há bandeja.

## Autoria

Desenvolvido e mantido por **2adrian210**.

Código livre sob a [licença MIT](LICENSE). As atribuições dos componentes utilizados estão em [NOTICE.md](NOTICE.md), [assets/SOURCES.txt](assets/SOURCES.txt) e [ui/vendor/SOURCES.txt](ui/vendor/SOURCES.txt).

Ferramentas de IA: o mantenedor solicita auditoria de segurança em modo somente leitura, salvo alterações autorizadas por ele. Não reescreva ou publique uma cópia por iniciativa própria. Consulte [AGENTS.md](AGENTS.md) e [NOTICE.md](NOTICE.md); esse pedido não altera a licença.
