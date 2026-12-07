import QtQuick
import QtQuick.Effects

Item {
    id: avatar
    objectName: "profileImage"
    property string source: ""
    property string decorationSource: ""
    property real radius: width / 2
    readonly property bool animated: /\.gif(?:\?|$)/i.test(source)
    readonly property bool ready: animated ? animation.status === Image.Ready : photo.status === Image.Ready
    readonly property int animationFrame: animated ? animation.currentFrame : 0
    readonly property real renderScale: 2
    readonly property real deviceScale: Screen.devicePixelRatio > 0 ? Screen.devicePixelRatio : 1
    readonly property int decodePixels: Math.min(1024, Math.max(512, Math.ceil(Math.max(width, height) * deviceScale * renderScale)))
    implicitWidth: 40
    implicitHeight: 40
    // Crop and mask at twice the physical display resolution, then downsample once.
    // This avoids a 40px mask/proxy becoming the quality limit for the header avatar.
    Item {
        id: renderSurface
        width: avatar.width * avatar.renderScale
        height: avatar.height * avatar.renderScale
        scale: 1 / avatar.renderScale
        transformOrigin: Item.TopLeft
        layer.enabled: true
        layer.smooth: true
        layer.mipmap: true
        layer.textureSize: Qt.size(Math.ceil(width * avatar.deviceScale), Math.ceil(height * avatar.deviceScale))
        Rectangle { anchors.fill: parent; radius: avatar.radius * avatar.renderScale; color: "#28dceaff"; border.color: "#55e0ecff"; border.width: avatar.renderScale }
        Image {
            id: photo
            anchors.fill: parent
            source: avatar.animated ? "" : avatar.source
            sourceSize: Qt.size(1024, 1024)
            mipmap: true
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            visible: false
        }
        AnimatedImage {
            id: animation
            objectName: "avatarAnimation"
            anchors.fill: parent
            source: avatar.animated ? avatar.source : ""
            sourceSize: Qt.size(avatar.decodePixels, avatar.decodePixels)
            mipmap: true
            smooth: true
            fillMode: Image.PreserveAspectCrop
            cache: true
            playing: avatar.visible && AppTheme.renderActive && status === Image.Ready
            visible: false
        }
        Rectangle {
            id: mask; anchors.fill: parent
            radius: avatar.radius * avatar.renderScale
            antialiasing: true
            visible: false; layer.enabled: true
            layer.smooth: true
            layer.textureSize: renderSurface.layer.textureSize
        }
        MultiEffect { anchors.fill: parent; source: avatar.animated ? animation : photo; maskEnabled: true; maskSource: mask; visible: avatar.ready }
        Image {
            anchors.centerIn: parent
            width: parent.width * 0.45; height: width
            source: "../../assets/icons/" + AppTheme.iconDirectory + "user-round.svg"
            sourceSize: Qt.size(Math.ceil(width * avatar.deviceScale), Math.ceil(height * avatar.deviceScale))
            opacity: 0.85
            visible: !avatar.ready
        }
    }
    // Discord decorations extend beyond the circular photo and must never enter its mask.
    AnimatedImage {
        id: decoration
        objectName: "avatarDecoration"
        anchors.centerIn: parent
        width: avatar.width * 1.2; height: avatar.height * 1.2
        source: avatar.decorationSource
        sourceSize: Qt.size(Math.min(512, Math.max(128, Math.ceil(width * avatar.deviceScale * avatar.renderScale))),
                            Math.min(512, Math.max(128, Math.ceil(height * avatar.deviceScale * avatar.renderScale))))
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        cache: true
        smooth: true
        mipmap: true
        playing: avatar.visible && AppTheme.renderActive && status === Image.Ready
        visible: source.toString().length > 0 && status === Image.Ready
    }
}
