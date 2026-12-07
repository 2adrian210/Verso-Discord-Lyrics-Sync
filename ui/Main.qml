import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import LiquidGlass
import "components"

ApplicationWindow {
    id: window
    objectName: "versoWindow"
    visible: true
    width: 1200; height: 800
    minimumWidth: 900; minimumHeight: 660
    title: "Verso"
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.CustomizeWindowHint | Qt.WindowMinimizeButtonHint | Qt.WindowCloseButtonHint
    font.family: "DM Sans"
    onVisibilityChanged: {
        if (visibility === Window.Maximized || visibility === Window.FullScreen)
            Qt.callLater(function() {
                if (window.visibility === Window.Maximized || window.visibility === Window.FullScreen)
                    window.showNormal()
            })
    }
    property string pane: ""
    property bool startupVisible: true
    Component.onCompleted: { if (backend.skipStartupCredits) startupVisible = false }
    property date now: new Date()
    property string notification: ""
    property string previousPane: ""
    property int paneDirection: 1
    property int paneEntryDelay: 0
    property Item stretchTarget: null
    property point stretchStart: Qt.point(0, 0)
    property point stretchGrip: Qt.point(0, 0)
    property bool stretchStarted: false
    property bool nativeDrag: false
    readonly property bool compactProfile: width < 1120 && pane !== ""
    readonly property bool effectsActive: visible && active && visibility !== Window.Minimized && visibility !== Window.Hidden
    Binding { target: AppTheme; property: "renderActive"; value: window.effectsActive }
    onEffectsActiveChanged: {
        if (effectsActive) window.now = new Date()
        else window.finishStretch()
    }

    function preservesNativeDrag(surface, point) {
        let item = surface
        let local = point
        let preserve = false
        while (item) {
            if (item.preserveNativeDrag === true) preserve = true
            const child = item.childAt(local.x, local.y)
            if (!child) break
            local = child.mapFromItem(item, local.x, local.y)
            item = child
        }
        return preserve
    }
    function finishStretch() {
        if (stretchTarget && stretchStarted) stretchTarget.releasePull()
        stretchTarget = null
        stretchStarted = false
    }
    Connections {
        target: surfaceInput
        function onPressed(x, y, draggable) {
            touchWaves.disturb(Qt.point(x, y))
            if (!draggable || window.startupVisible || AppTheme.stretchGain <= 0) return
            window.finishStretch()
            const surfaces = [wallpaperPanel, lyricsPanel, settings, account, dock, player]
            for (let i = 0; i < surfaces.length; ++i) {
                const surface = surfaces[i]
                if (!surface.visible || surface.opacity < 0.5) continue
                const point = surface.mapFromItem(null, x, y)
                if (point.x < 0 || point.y < 0 || point.x >= surface.width || point.y >= surface.height) continue
                window.stretchTarget = surface
                window.stretchStart = Qt.point(x, y)
                window.stretchGrip = point
                window.nativeDrag = window.preservesNativeDrag(surface, point)
                surface.resetPull()
                surface.translatePull = !window.nativeDrag
                break
            }
        }
        function onMoved(x, y) {
            if (!window.stretchTarget) return
            const dx = x - window.stretchStart.x
            const dy = y - window.stretchStart.y
            if (!window.stretchStarted && dx * dx + dy * dy > 14 * 14) {
                window.stretchStarted = true
                if (!window.nativeDrag) surfaceInput.cancelControlPress()
                window.stretchTarget.beginPull(window.stretchGrip)
            }
            if (window.stretchStarted) window.stretchTarget.pullTo(dx, dy)
        }
        function onReleased(x, y, dragged) { window.finishStretch() }
        function onCanceled() { window.finishStretch() }
    }
    onPaneChanged: {
        window.finishStretch()
        const order = ["", "account", "settings", "wallpaper", "lyrics"]
        paneDirection = order.indexOf(pane) >= order.indexOf(previousPane) ? 1 : -1
        paneEntryDelay = previousPane.length > 0 && pane.length > 0 ? 90 : 0
        previousPane = pane
    }
    readonly property color textColor: AppTheme.text
    readonly property color mutedColor: AppTheme.muted
    function togglePane(name) { pane = pane === name ? "" : name }
    function timeLabel(seconds) {
        const n = Math.max(0, Math.floor(seconds))
        return Math.floor(n / 60) + ":" + (n % 60 < 10 ? "0" : "") + (n % 60)
    }
    function capture(path) {
        captureRoot.grabToImage(function(result) { result.saveToFile(path) })
    }
    function glassDiagnostics() {
        return "Glass shader log: " + (dock.shaderLog || player.shaderLog || account.shaderLog || "no errors")
    }
    Timer { interval: 1000; running: window.effectsActive; repeat: true; onTriggered: window.now = new Date() }
    Timer { id: toastTimer; interval: 4200; onTriggered: window.notification = "" }
    Connections {
        target: backend
        function onToast(message) {
            window.notification = message
            if (message.toLowerCase().indexOf("token") >= 0 && !backend.tokenConfigured) window.pane = "account"
            toastTimer.restart()
        }
    }
    Shortcut { sequence: "Escape"; onActivated: { if (window.startupVisible) window.startupVisible = false; else window.pane = "" } }
    Shortcut { sequence: "Ctrl+1"; enabled: !window.startupVisible; onActivated: window.pane = "" }
    Shortcut { sequence: "Ctrl+2"; enabled: !window.startupVisible; onActivated: window.togglePane("account") }
    Shortcut { sequence: "Ctrl+3"; enabled: !window.startupVisible; onActivated: window.togglePane("settings") }
    WindowMotion { id: windowMotion; targetWindow: window; pointerState: backend; effectsEnabled: AppTheme.stretchGain > 0 }

    Item {
        id: captureRoot
        anchors.fill: parent
        Item {
            id: scene
            anchors.fill: parent
            clip: true
            layer.enabled: (window.visibility !== Window.Maximized && window.visibility !== Window.FullScreen) || (backend.liquidGlassEnabled && (windowMotion.waterActive || touchWaves.active))
            layer.smooth: true
            layer.effect: ShaderEffect {
                property var source
                property point uSize: Qt.point(scene.width, scene.height)
                property real uRadius: 32
                property real uEnergy: windowMotion.waterEnergy * 0.6 * AppTheme.stretchGain
                property real uTime: windowMotion.waterPhase
                property point uDirection: windowMotion.waterDirection
                property point uDrag: Qt.point(windowMotion.dragLag.x * 0.65 * AppTheme.stretchGain, windowMotion.dragLag.y * 0.65 * AppTheme.stretchGain)
                property point uGrip: windowMotion.grip
                property vector4d uTap0: touchWaves.impulse0
                property vector4d uTap1: touchWaves.impulse1
                property vector4d uTap2: touchWaves.impulse2
                property real uWaveIntensity: AppTheme.waveGain
                property real uClip: window.visibility !== Window.Maximized && window.visibility !== Window.FullScreen ? 1 : 0
                fragmentShader: "shaders/window-water.frag.qsb"
            }
            // This item contains only the actual backdrop. Every glass surface samples it live.
            Item {
                id: wallpaper
                anchors.fill: parent
                Image {
                    anchors.fill: parent
                    source: backend.wallpaperUrl
                    sourceSize: Qt.size(2400, 1600)
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    cache: true
                }
                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#14081324" }
                        GradientStop { position: 0.5; color: "#05081324" }
                        GradientStop { position: 1; color: "#42040b17" }
                    }
                }
                Rectangle {
                    objectName: "wallpaperShade"
                    anchors.fill: parent
                    color: "#68040b17"
                }
            }
            MouseArea {
                objectName: "canvasInput"
                anchors.fill: parent
                onClicked: window.pane = ""
            }

            // Small floating window controls; the rest of the canvas stays open.
            MouseArea {
                objectName: "windowDragArea"
                x: 0; y: 0; width: parent.width - 110; height: 66
                onPressed: mouse => { windowMotion.beginDrag(Qt.point(mouse.x / window.width, mouse.y / window.height)); window.startSystemMove() }
                onReleased: windowMotion.finishDrag()
                onCanceled: if (!backend.primaryPointerPressed()) windowMotion.finishDrag()
            }
            Row {
                x: 32; y: 28; spacing: 9
                Image { source: "../assets/icons/" + AppTheme.iconDirectory + "audio-lines.svg"; width: 23; height: 23; sourceSize: Qt.size(23,23) }
                LabelText { text: "verso"; color: window.textColor; font.pixelSize: 18; font.weight: Font.DemiBold; font.letterSpacing: -0.5 }
            }
            Row {
                anchors.right: parent.right; anchors.rightMargin: 20; y: 19; spacing: 6
                IconButton { width: 34; height: 34; iconSize: 15; iconName: "minus"; backdrop: wallpaper; hint: "Minimizar"; glass: false; onClicked: window.showMinimized() }
                IconButton { width: 34; height: 34; iconSize: 17; iconName: "x"; backdrop: wallpaper; hint: "Fechar"; glass: false; onClicked: window.close() }
            }
            Item {
                id: mainContent
                objectName: "mainContent"
                anchors.fill: parent
                property real presence: window.startupVisible ? 0 : 1
                readonly property bool moving: homeArrival.running
                opacity: presence
                visible: opacity > 0
                enabled: !window.startupVisible
                Behavior on presence {
                    enabled: AppTheme.motionEnabled
                    SequentialAnimation {
                        id: homeArrival
                        PauseAnimation { duration: window.startupVisible ? 0 : 140 }
                        NumberAnimation { duration: 330; easing.type: Easing.OutCubic }
                    }
                }
                transform: Translate { y: (1 - mainContent.presence) * (AppTheme.stretchGain > 0 ? 16 : 0) }

                GlassPane {
                    id: status
                    anchors.horizontalCenter: parent.horizontalCenter; y: 22
                    width: 204; height: 38; radius: 19
                    backdrop: wallpaper
                    tint: AppTheme.glassTint
                    Row {
                        anchors.centerIn: parent; spacing: 8
                        Rectangle { width: 5; height: 5; radius: 3; anchors.verticalCenter: parent.verticalCenter; color: backend.running ? "#9cecc9" : "#bac8dc" }
                        LabelText { text: backend.running ? (backend.preview ? "Teste de letras" : "Status ativo") : "Sincronização desligada"; color: window.textColor; font.pixelSize: 11; font.weight: Font.Medium }
                    }
                }

                Item {
                    x: 42; y: 96; width: window.compactProfile ? 48 : 240; height: 50
                    Avatar { id: headerAvatar; source: backend.avatarUrl; decorationSource: backend.avatarDecorationUrl; width: 48; height: 48 }
                    Column {
                        x: 60; anchors.verticalCenter: headerAvatar.verticalCenter; spacing: 3
                        opacity: window.compactProfile ? 0 : 1
                        visible: opacity > 0.001
                        Behavior on opacity { enabled: AppTheme.motionEnabled; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                        LabelText { text: backend.profileName; color: window.textColor; font.pixelSize: 13; font.weight: Font.Medium; width: 178; elide: Text.ElideRight }
                        LabelText { text: backend.tokenConfigured ? (backend.profileValid ? "Discord conectado" : "Conectando…") : "Conectar Discord"; color: window.mutedColor; font.pixelSize: 10 }
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: window.togglePane("account") }
                }

                Column {
                    id: clock
                    objectName: "homeClock"
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: Math.max(102, parent.height * 0.16)
                    spacing: -5
                    opacity: window.pane === "" ? 1 : 0
                    visible: opacity > 0.001
                    Behavior on opacity { enabled: AppTheme.motionEnabled; NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                    LabelText {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: window.now.toLocaleDateString(Qt.locale("pt_BR"), "dddd, d 'de' MMMM")
                        color: window.mutedColor; font.pixelSize: 13; font.weight: Font.Medium
                    }
                    GlassClock {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatTime(window.now, "HH:mm")
                        backdrop: wallpaper
                        pixelSize: Math.min(94, window.height * 0.118)
                        glassEnabled: backend.liquidGlassEnabled && backend.clockGlassEnabled && !AppTheme.lightweight
                        lightTheme: AppTheme.darkText
                    }
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter; spacing: 7
                        Image { source: "../assets/icons/" + AppTheme.iconDirectory + "headphones.svg"; width: 12; height: 12; sourceSize: Qt.size(12,12); opacity: 0.7; anchors.verticalCenter: parent.verticalCenter }
                        LabelText { text: backend.playing ? "Reproduzindo" : "Nenhuma música em reprodução"; color: window.mutedColor; font.pixelSize: 11 }
                    }
                }

                ElasticGlassPane {
                    id: player
                    objectName: "playerGlass"
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: parent.height - height - 154
                    width: Math.min(520, parent.width - 100); height: 194
                    backdrop: wallpaper
                    tint: AppTheme.glassTint
                    opacity: window.pane === "" ? 1 : 0
                    visible: opacity > 0
                    Behavior on opacity { enabled: AppTheme.motionEnabled; NumberAnimation { duration: window.pane === "" ? 250 : 120; easing.type: Easing.OutCubic } }
                    Rectangle {
                        x: 24; y: 24; width: 63; height: 63; radius: 19
                        color: "#19b3d5ff"; border.color: "#24e7f2ff"
                        Image { anchors.centerIn: parent; width: 27; height: 27; source: "../assets/icons/" + AppTheme.iconDirectory + "music-2.svg"; sourceSize: Qt.size(27,27); opacity: 0.85 }
                        Avatar { anchors.fill: parent; radius: 19; source: backend.artworkUrl; visible: backend.artworkUrl.length > 0 }
                    }
                    Column {
                        x: 104; y: 26; width: parent.width - 204; spacing: 6
                        LabelText { text: backend.playing ? "Em reprodução" : "Sua música"; color: window.mutedColor; font.pixelSize: 10; font.weight: Font.Medium }
                        LabelText { text: backend.title; color: window.textColor; font.pixelSize: 20; font.weight: Font.DemiBold; width: parent.width; elide: Text.ElideRight }
                        LabelText { text: backend.artist; color: window.mutedColor; font.pixelSize: 11; width: parent.width; elide: Text.ElideRight }
                    }
                    IconButton {
                        x: parent.width - 78; y: 30; width: 52; height: 52; iconSize: 21
                        iconName: backend.playing ? "pause" : "play"; backdrop: wallpaper
                        hint: backend.playing ? "Pausar música" : "Reproduzir música"
                        enabled: backend.title !== "Nenhuma música"
                        onClicked: backend.togglePlayback()
                    }
                    Rectangle { x: 25; y: 108; width: parent.width - 50; height: 1; color: "#20dcecff" }
                    LabelText {
                        x: 26; y: 123; width: parent.width - 52
                        text: backend.lyric; color: window.textColor; font.pixelSize: 13
                        elide: Text.ElideRight; maximumLineCount: 1
                    }
                    Rectangle {
                        x: 26; y: 164; width: parent.width - 136; height: 3; radius: 1.5; color: "#28e0edff"
                        Rectangle { height: parent.height; radius: parent.radius; color: "#d3e7ff"; width: parent.width * (backend.duration > 0 ? Math.min(1, backend.position / backend.duration) : 0) }
                    }
                    LabelText { x: parent.width - 99; y: 158; text: window.timeLabel(backend.position); color: window.mutedColor; font.pixelSize: 9 }
                    IconButton {
                        x: parent.width - 61; y: 146; width: 36; height: 36; iconSize: 17
                        iconName: "radio"; backdrop: wallpaper; selected: backend.running && !backend.preview
                        hint: backend.running ? "Parar sincronização" : "Ativar status no Discord"
                        onClicked: {
                            if (!backend.tokenConfigured && !backend.running) window.pane = "account"
                            else backend.startStopSync()
                        }
                    }
                }

                // A single icon dock instead of page navigation chrome.
                ElasticGlassPane {
                    id: dock
                    objectName: "dockGlass"
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom; anchors.bottomMargin: 34
                    width: 306; height: 68; radius: 34
                    readonly property int selectedIndex: Math.max(0, ["", "account", "settings", "wallpaper", "lyrics"].indexOf(window.pane))
                    backdrop: wallpaper; tint: AppTheme.glassTint
                    Row {
                        anchors.centerIn: parent; spacing: 9
                        IconButton { iconName: "audio-lines"; backdrop: wallpaper; selected: window.pane === ""; hint: "Agora · Ctrl+1"; onClicked: window.pane = "" }
                        IconButton { iconName: "user-round"; backdrop: wallpaper; selected: window.pane === "account"; hint: "Conta · Ctrl+2"; onClicked: window.togglePane("account") }
                        IconButton { iconName: "sliders-horizontal"; backdrop: wallpaper; selected: window.pane === "settings"; hint: "Ajustes · Ctrl+3"; onClicked: window.togglePane("settings") }
                        IconButton { iconName: "image"; backdrop: wallpaper; selected: window.pane === "wallpaper"; hint: "Wallpaper"; onClicked: window.togglePane("wallpaper") }
                        IconButton { iconName: "captions"; backdrop: wallpaper; selected: window.pane === "lyrics"; hint: "Letras e status"; onClicked: window.togglePane("lyrics") }
                    }
                    Rectangle {
                        objectName: "dockSelectionMarker"
                        x: 15 + dock.selectedIndex * 57 + 17
                        y: 59; width: 14; height: 2; radius: 1
                        color: AppTheme.accent
                        Behavior on x {
                            enabled: AppTheme.motionEnabled
                            NumberAnimation { duration: 360; easing.type: Easing.OutBack; easing.overshoot: 0.75 }
                        }
                    }
                }

                MotionStage {
                    id: accountStage
                    surface: account
                    x: (parent.width - width) / 2; y: (parent.height - height) / 2 - 16
                    width: 490; height: Math.min(540, parent.height - 160)
                    shown: window.pane === "account"; direction: window.paneDirection
                    entryDelay: window.paneEntryDelay
                    AccountPane {
                        id: account
                        objectName: "accountGlass"
                        width: parent.width; height: parent.height
                        backdrop: wallpaper; externalMotion: accountStage.moving
                        onCloseRequested: window.pane = ""
                    }
                }
                MotionStage {
                    id: settingsStage
                    surface: settings
                    x: (parent.width - width) / 2; y: (parent.height - height) / 2 - 16
                    width: 490; height: Math.min(600, parent.height - 160)
                    shown: window.pane === "settings"; direction: window.paneDirection
                    entryDelay: window.paneEntryDelay
                    PreferencesPane {
                        id: settings
                        objectName: "settingsGlass"
                        width: parent.width; height: parent.height
                        backdrop: wallpaper; externalMotion: settingsStage.moving
                        onCloseRequested: window.pane = ""
                    }
                }
                MotionStage {
                    id: lyricsStage
                    surface: lyricsPanel
                    x: (parent.width - width) / 2; y: (parent.height - height) / 2 - 16
                    width: 540; height: Math.min(566, parent.height - 160)
                    shown: window.pane === "lyrics"; direction: window.paneDirection
                    entryDelay: window.paneEntryDelay
                    LyricsPane {
                        id: lyricsPanel
                        objectName: "lyricsSettingsGlass"
                        width: parent.width; height: parent.height
                        backdrop: wallpaper; externalMotion: lyricsStage.moving
                        onCloseRequested: window.pane = ""
                    }
                }

                MotionStage {
                    id: wallpaperStage
                    surface: wallpaperPanel
                    x: (parent.width - width) / 2; y: (parent.height - height) / 2 - 16
                    width: 470; height: 405
                    shown: window.pane === "wallpaper"; direction: window.paneDirection
                    entryDelay: window.paneEntryDelay
                    ElasticGlassPane {
                        id: wallpaperPanel
                        objectName: "wallpaperGlass"
                        width: parent.width; height: parent.height
                        backdrop: wallpaper; externalMotion: wallpaperStage.moving
                        MouseArea { anchors.fill: parent; onPressed: mouse => mouse.accepted = true }
                        LabelText { x: 28; y: 27; text: "Wallpaper"; color: window.textColor; font.pixelSize: 19; font.weight: Font.DemiBold }
                        IconButton { x: parent.width - 62; y: 18; width: 38; height: 38; iconSize: 17; iconName: "x"; backdrop: wallpaper; hint: "Fechar"; onClicked: window.pane = "" }
                        Rectangle {
                            x: 28; y: 85; width: parent.width - 56; height: 206; radius: 17; clip: true; color: "#0d1724"
                            Image { anchors.fill: parent; source: backend.wallpaperUrl; fillMode: Image.PreserveAspectCrop; asynchronous: true }
                        }
                        LabelText { x: 30; y: 316; text: "Imagem de fundo"; color: window.textColor; font.pixelSize: 13; font.weight: Font.Medium }
                        LabelText { x: 30; y: 342; text: "JPG, PNG ou WebP"; color: window.mutedColor; font.pixelSize: 11 }
                        IconButton { x: parent.width - 136; y: 316; iconName: "rotate-ccw"; backdrop: wallpaper; hint: "Restaurar wallpaper"; onClicked: backend.resetWallpaper() }
                        IconButton { x: parent.width - 78; y: 316; iconName: "upload"; backdrop: wallpaper; hint: "Escolher wallpaper do PC"; onClicked: backend.chooseWallpaper() }
                    }
                }

                GlassPane {
                    anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 148
                    width: Math.min(580, toastText.implicitWidth + 50); height: 38; radius: 19
                    backdrop: wallpaper; visible: window.notification.length > 0
                    tint: AppTheme.glassTint
                    LabelText { id: toastText; anchors.centerIn: parent; text: window.notification; color: window.textColor; font.pixelSize: 11 }
                }
            }
            StartupIntro {
                id: startupIntro
                objectName: "startupIntro"
                anchors.fill: parent
                z: 10
                opacity: window.startupVisible ? 1 : 0
                visible: opacity > 0.001
                enabled: window.startupVisible
                backdrop: wallpaper
                avatarSource: Qt.resolvedUrl("../assets/creator-portrait.png")
                skipNextTime: backend.skipStartupCredits
                onSkipNextTimeToggled: function(checked) { backend.setSkipStartupCredits(checked) }
                onContinueRequested: { window.finishStretch(); window.pane = ""; window.startupVisible = false }
                Behavior on opacity { enabled: AppTheme.motionEnabled; NumberAnimation { duration: 190; easing.type: Easing.OutCubic } }
            }
            WindowFrame {
                anchors.fill: parent
                backdrop: wallpaper
                radius: 32
                visible: window.visibility !== Window.Maximized && window.visibility !== Window.FullScreen
                glassEnabled: backend.liquidGlassEnabled
            }
            SurfaceWaves {
                id: touchWaves
                anchors.fill: parent
                z: 1000
                enabled: AppTheme.waveGain > 0
            }
            MouseArea { anchors.right: parent.right; anchors.bottom: parent.bottom; width: 14; height: 14; cursorShape: Qt.SizeFDiagCursor; onPressed: window.startSystemResize(Qt.RightEdge | Qt.BottomEdge) }
            MouseArea { anchors.left: parent.left; anchors.bottom: parent.bottom; width: 14; height: 14; cursorShape: Qt.SizeBDiagCursor; onPressed: window.startSystemResize(Qt.LeftEdge | Qt.BottomEdge) }
        }
        GlassCursor {
            objectName: "liquidCursor"
            backdrop: scene
            pointerState: cursorState
        }
    }
}
