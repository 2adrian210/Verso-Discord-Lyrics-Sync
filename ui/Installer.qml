import QtQuick
import QtQuick.Window
import QtQuick.Controls
import LiquidGlass
import "components"

ApplicationWindow {
    id: window
    objectName: "versoInstallerWindow"
    visible: true
    width: 900
    height: 620
    minimumWidth: 820
    minimumHeight: 560
    title: "Instalar Verso"
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint
    font.family: "DM Sans"
    readonly property bool effectsActive: visible && active && visibility !== Window.Minimized && visibility !== Window.Hidden
    readonly property real sideMargin: width < 860 ? 52 : 64
    readonly property real columnWidth: width < 860 ? 322 : 344
    Binding { target: AppTheme; property: "renderActive"; value: window.effectsActive }

    function capture(path) {
        captureRoot.grabToImage(function(result) { result.saveToFile(path) })
    }
    function glassDiagnostics() {
        return "Installer glass: " + (optionsMaterial.shaderLog || "no errors")
    }
    onClosing: function(close) { close.accepted = setup.canClose }
    Connections {
        target: setup
        function onRequestWindowClose() { window.close() }
    }
    Shortcut { sequence: "Escape"; enabled: setup.canClose; onActivated: setup.requestClose() }

    component CopyText: Text {
        font.family: "DM Sans"
        font.pixelSize: 14
        color: "#c3d0e0"
        wrapMode: Text.WordWrap
    }
    component Heading: Text {
        font.family: "DM Sans"
        font.pixelSize: 41
        font.weight: Font.DemiBold
        font.letterSpacing: -1.6
        lineHeight: 1.1
        color: "#f5f8ff"
        textFormat: Text.PlainText
    }
    component PhasePage: Item {
        property string phaseName
        readonly property bool current: setup.phase === phaseName
        readonly property bool moving: phaseOpacity.running || phaseTranslation.running
        opacity: current ? 1 : 0
        visible: opacity > 0
        enabled: current
        transform: Translate {
            y: current ? 0 : 10
            Behavior on y { NumberAnimation { id: phaseTranslation; duration: 270; easing.type: Easing.OutCubic } }
        }
        Behavior on opacity { NumberAnimation { id: phaseOpacity; duration: 270; easing.type: Easing.OutCubic } }
    }
    component ActionButton: AbstractButton {
        id: action
        property bool primary: true
        property string trailingIcon: "arrow-right"
        implicitWidth: 204
        implicitHeight: 54
        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        Accessible.name: text
        readonly property bool moving: buttonScaleAnimation.running
        Keys.onReturnPressed: action.clicked()
        Keys.onEnterPressed: action.clicked()
        scale: down ? 0.98 : hovered ? 1.015 : 1
        Behavior on scale { enabled: AppTheme.motionEnabled; NumberAnimation { id: buttonScaleAnimation; duration: 130; easing.type: Easing.OutCubic } }
        background: Item {
            GlassPane {
                anchors.fill: parent
                radius: 18
                backdrop: wallpaper
                pressure: action.down ? 0.8 : 0
            }
            Rectangle {
                anchors.fill: parent
                radius: 18
                color: action.primary ? (action.hovered ? "#30b8d7ff" : "#22b1d1ff") : (action.hovered ? "#12ffffff" : "#04ffffff")
                border.color: action.activeFocus ? "#e5f4ff" : action.primary ? "#72dbedff" : "#28d5e9ff"
                Behavior on color { ColorAnimation { duration: 120 } }
            }
        }
        contentItem: Item {
            Text {
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: action.trailingIcon.length ? -11 : 0
                text: action.text
                font.family: "DM Sans"
                font.pixelSize: 15
                font.weight: Font.DemiBold
                color: "#f6f9ff"
            }
            Image {
                width: 19; height: 19
                anchors.right: parent.right
                anchors.rightMargin: 20
                anchors.verticalCenter: parent.verticalCenter
                visible: action.trailingIcon.length > 0
                source: action.trailingIcon.length ? "../assets/icons/" + action.trailingIcon + ".svg" : ""
                sourceSize: Qt.size(38, 38)
            }
        }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }

    Item {
        id: captureRoot
        anchors.fill: parent
        Item {
            id: scene
            anchors.fill: parent
            clip: true
            // Clip the entire rendered scene to true alpha, including wallpaper and glass.
            layer.enabled: true
            layer.smooth: true
            layer.effect: ShaderEffect {
                property var source
                property point uSize: Qt.point(scene.width, scene.height)
                property real uRadius: 30
                fragmentShader: "shaders/window-clip.frag.qsb"
            }
            Item {
                id: wallpaper
                anchors.fill: parent
                Image {
                    anchors.fill: parent
                    source: "../assets/wallpaper.jpg"
                    sourceSize: Qt.size(1800, 1240)
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    cache: true
                }
                Rectangle { anchors.fill: parent; color: "#68040b17" }
                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#20081324" }
                        GradientStop { position: 0.6; color: "#08081324" }
                        GradientStop { position: 1; color: "#47040b17" }
                    }
                }
            }

            // The drag surface stops before the window controls.
            MouseArea {
                x: 0; y: 0
                width: parent.width - 128; height: 78
                onPressed: window.startSystemMove()
            }
            Row {
                x: 29; y: 28
                spacing: 10
                Image {
                    width: 25; height: 25
                    source: "../assets/verso-app.svg"
                    sourceSize: Qt.size(50, 50)
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Verso"
                    font.family: "DM Sans"
                    font.pixelSize: 16
                    font.weight: Font.DemiBold
                    color: "#f0f5fc"
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "INSTALADOR"
                    font.family: "DM Sans"
                    font.pixelSize: 9
                    font.weight: Font.Medium
                    font.letterSpacing: 1.5
                    color: "#93a6bf"
                }
            }
            Row {
                anchors.right: parent.right
                anchors.rightMargin: 21
                y: 20
                spacing: 6
                IconButton {
                    width: 38; height: 38
                    iconSize: 17
                    iconName: "minus"
                    hint: "Minimizar"
                    glass: false
                    backdrop: wallpaper
                    onClicked: window.showMinimized()
                }
                IconButton {
                    objectName: "setupCloseButton"
                    width: 38; height: 38
                    iconSize: 17
                    iconName: "x"
                    hint: setup.canClose ? "Fechar" : "Aguarde a instalação"
                    glass: false
                    backdrop: wallpaper
                    enabled: setup.canClose
                    onClicked: setup.requestClose()
                }
            }

            Item {
                id: content
                x: window.sideMargin
                y: Math.round(128 + (window.height - 620) * 0.46)
                width: parent.width - window.sideMargin * 2
                height: 400
                Image {
                    x: 0; y: 0
                    width: 88; height: 88
                    source: "../assets/verso-app.svg"
                    sourceSize: Qt.size(176, 176)
                }

                PhasePage {
                    anchors.fill: parent
                    phaseName: "ready"
                    Heading {
                        x: 0; y: 116
                        text: setup.isUpgrade ? "Atualize o seu\nVerso." : "Instale o seu\nVerso."
                    }
                    CopyText {
                        x: 1; y: 224
                        width: 310
                        text: "Letras da sua música no Discord."
                    }
                    GlassPane {
                        id: optionsMaterial
                        x: parent.width - width; y: 109
                        width: window.columnWidth; height: 194
                        radius: 24
                        backdrop: wallpaper
                        Rectangle {
                            anchors.fill: parent; radius: 24
                            color: "#0a9cb4d4"
                            border.color: "#18d5e8ff"
                        }
                        Text {
                            x: 22; y: 20
                            text: "PASTA DE INSTALAÇÃO"
                            font.family: "DM Sans"; font.pixelSize: 9
                            font.weight: Font.Medium; font.letterSpacing: 1.35
                            color: "#9eafc5"
                        }
                        Text {
                            x: 22; y: 45
                            width: parent.width - 89
                            text: setup.installDir
                            textFormat: Text.PlainText
                            elide: Text.ElideMiddle
                            font.family: "DM Sans"; font.pixelSize: 12
                            color: "#e3ecf8"
                            Accessible.name: "Pasta de instalação: " + setup.installDir
                        }
                        IconButton {
                            objectName: "setupFolderButton"
                            x: parent.width - 58; y: 31
                            width: 38; height: 38
                            iconSize: 17; iconName: "upload"
                            hint: "Escolher pasta"
                            backdrop: wallpaper
                            onClicked: setup.chooseInstallDir()
                        }
                        Rectangle {
                            x: 22; y: 88
                            width: parent.width - 44; height: 1
                            color: "#18d8e8ff"
                        }
                        Text {
                            x: 22; y: 114
                            text: "Atalho na área de trabalho"
                            font.family: "DM Sans"; font.pixelSize: 13
                            color: "#edf3fc"
                        }
                        Text {
                            x: 22; y: 139
                            text: "Para abrir o Verso com um clique."
                            font.family: "DM Sans"; font.pixelSize: 10
                            color: "#a2b4cb"
                        }
                        SettingsSwitch {
                            objectName: "setupDesktopSwitch"
                            x: parent.width - 76; y: 114
                            checked: setup.desktopShortcut
                            Accessible.name: "Criar atalho na área de trabalho"
                            onToggled: setup.setDesktopShortcut(checked)
                        }
                    }
                    ActionButton {
                        objectName: "setupInstallButton"
                        x: parent.width - width; y: 323
                        width: window.columnWidth
                        text: setup.isUpgrade ? "Atualizar Verso" : "Instalar Verso"
                        onClicked: setup.startInstallation()
                    }
                }

                PhasePage {
                    anchors.fill: parent
                    phaseName: "installing"
                    Heading { x: 0; y: 116; text: "Preparando o\nseu Verso." }
                    CopyText { x: 1; y: 224; width: 298; text: "Aguarde enquanto a instalação é concluída." }
                    GlassPane {
                        x: parent.width - width; y: 144
                        width: window.columnWidth; height: 159
                        radius: 24; backdrop: wallpaper
                        Text {
                            x: 23; y: 24
                            text: "INSTALANDO"
                            font.family: "DM Sans"; font.pixelSize: 9; font.weight: Font.Medium
                            font.letterSpacing: 1.35; color: "#9eafc5"
                        }
                        Text {
                            x: 23; y: 49
                            width: parent.width - 46
                            text: setup.statusText
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            font.family: "DM Sans"; font.pixelSize: 13; color: "#edf3fc"
                        }
                        Rectangle {
                            objectName: "setupProgressBar"
                            x: 23; y: 89
                            width: parent.width - 46; height: 5; radius: 2.5
                            color: "#24c3dbf7"
                            Accessible.role: Accessible.ProgressBar
                            Accessible.name: "Progresso da instalação"
                            Accessible.description: Math.round(Math.max(0, Math.min(1, setup.progress)) * 100) + "%"
                            Rectangle {
                                width: parent.width * Math.max(0, Math.min(1, setup.progress))
                                height: parent.height; radius: parent.radius
                                color: "#c0deff"
                                Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                            }
                        }
                        Text {
                            anchors.right: parent.right; anchors.rightMargin: 23
                            y: 108
                            text: Math.round(Math.max(0, Math.min(1, setup.progress)) * 100) + "%"
                            font.family: "DM Sans"; font.pixelSize: 11; color: "#b9cbe2"
                        }
                    }
                }

                PhasePage {
                    anchors.fill: parent
                    phaseName: "success"
                    Heading { x: 0; y: 116; text: "Seu Verso\nestá pronto." }
                    CopyText { x: 1; y: 224; width: 290; text: "Abra o app para começar." }
                    Item {
                        x: parent.width - window.columnWidth; y: 145
                        width: window.columnWidth; height: 120
                        GlassPane {
                            x: 0; y: 0; width: 49; height: 49
                            radius: 24.5; backdrop: wallpaper
                            Image {
                                anchors.centerIn: parent; width: 22; height: 22
                                source: "../assets/icons/check.svg"; sourceSize: Qt.size(44, 44)
                            }
                        }
                        Text {
                            x: 65; y: 4
                            text: "Instalação concluída"
                            font.family: "DM Sans"; font.pixelSize: 15; font.weight: Font.Medium
                            color: "#f3f7ff"
                        }
                        CopyText {
                            x: 65; y: 29; width: parent.width - 65
                            text: "Tudo certo por aqui."
                            font.pixelSize: 12
                        }
                    }
                    ActionButton {
                        objectName: "setupLaunchButton"
                        x: parent.width - width; y: 268
                        width: window.columnWidth
                        text: "Abrir Verso"
                        onClicked: setup.launchApp()
                    }
                    TextAction {
                        objectName: "setupFinishButton"
                        x: parent.width - window.columnWidth / 2 - width / 2; y: 333
                        text: "Fechar"
                        backdrop: wallpaper
                        onClicked: setup.requestClose()
                    }
                }

                PhasePage {
                    anchors.fill: parent
                    phaseName: "error"
                    Heading { x: 0; y: 116; font.pixelSize: 37; text: "Não foi possível\nconcluir." }
                    CopyText { x: 1; y: 218; width: 290; text: "Você pode tentar novamente." }
                    GlassPane {
                        x: parent.width - width; y: 109
                        width: window.columnWidth; height: 144
                        radius: 24; backdrop: wallpaper
                        Text {
                            x: 22; y: 21
                            text: "A INSTALAÇÃO PAROU"
                            font.family: "DM Sans"; font.pixelSize: 9; font.weight: Font.Medium
                            font.letterSpacing: 1.2; color: "#e6c7c3"
                        }
                        CopyText {
                            x: 22; y: 47
                            width: parent.width - 44; height: 75
                            text: setup.errorText || "Ocorreu um erro durante a instalação."
                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                            maximumLineCount: 4
                            font.pixelSize: 12; color: "#e4e9f1"
                        }
                    }
                    ActionButton {
                        objectName: "setupRetryButton"
                        x: parent.width - width; y: 273
                        width: window.columnWidth
                        text: "Tentar novamente"
                        trailingIcon: "rotate-ccw"
                        onClicked: setup.retry()
                    }
                    TextAction {
                        objectName: "setupLogButton"
                        x: parent.width - window.columnWidth / 2 - width / 2; y: 338
                        text: "Ver log"
                        backdrop: wallpaper
                        onClicked: setup.openLog()
                    }
                }
            }

            Text {
                x: window.sideMargin
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 29
                text: "VERSO  /  DISCORD LYRICS SYNC"
                font.family: "DM Sans"; font.pixelSize: 8
                font.weight: Font.Medium; font.letterSpacing: 1.45
                color: "#8095af"
            }
            WindowFrame {
                anchors.fill: parent
                radius: 30
                backdrop: wallpaper
                glassEnabled: backend.liquidGlassEnabled
            }
        }
    }
    GlassCursor { backdrop: captureRoot; pointerState: cursorState }
}
