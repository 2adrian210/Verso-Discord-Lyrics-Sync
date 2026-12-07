import QtQuick

Item {
    id: view
    objectName: "selectedEmojiPreview"
    property var emoji: ({id: "", name: "🎵", animated: false})
    readonly property bool custom: !!(emoji && emoji.id)
    readonly property string imageSource: !custom ? "" : emoji.url || ("https://cdn.discordapp.com/emojis/" + emoji.id + (emoji.animated ? ".gif" : ".png") + "?size=128&quality=lossless")
    implicitWidth: 36; implicitHeight: 36
    Accessible.name: emoji && emoji.name ? emoji.name : "Emoji selecionado"
    Text {
        anchors.fill: parent
        visible: !view.custom
        text: view.emoji && view.emoji.name ? view.emoji.name : ""
        font.pixelSize: Math.round(Math.min(view.width, view.height) * 0.78)
        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
    }
    AnimatedImage {
        id: picture
        anchors.fill: parent
        visible: view.custom
        source: view.imageSource
        sourceSize: Qt.size(96,96)
        fillMode: Image.PreserveAspectFit
        smooth: true; mipmap: true; cache: true
        playing: view.visible && AppTheme.renderActive && status === Image.Ready
    }
}
