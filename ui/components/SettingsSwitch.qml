import QtQuick
import QtQuick.Controls

Switch {
    id: control
    width: 60; height: 36
    readonly property bool jellyEnabled: AppTheme.motionEnabled && AppTheme.stretchGain > 0 && visible
    property real compression: down && jellyEnabled ? AppTheme.stretchGain : 0
    Behavior on compression {
        enabled: control.jellyEnabled
        NumberAnimation { id: pressMotion; duration: control.down ? 100 : 300; easing.type: Easing.OutBack; easing.overshoot: 1.05 }
    }
    indicator: Rectangle {
        x: 6; y: 5; width: 46; height: 26; radius: 13
        color: control.checked ? "#78a6d5" : "#34e0edff"; border.color: "#40dfedff"
        Behavior on color { enabled: AppTheme.motionEnabled && control.visible; ColorAnimation { duration: 150 } }
        transform: Scale {
            origin.x: control.checked ? 33 : 13; origin.y: 13
            xScale: 1 + control.compression * 0.025
            yScale: 1 - control.compression * 0.045
        }
        Rectangle {
            id: thumb
            x: control.checked ? 43 - width : 3
            y: (parent.height - height) * 0.5
            width: 20 + control.compression * 5; height: 20 - control.compression * 1.5
            radius: height * 0.5; color: "#f0f7ff"
            Behavior on x {
                enabled: control.jellyEnabled
                NumberAnimation { id: glideMotion; duration: 330; easing.type: Easing.OutBack; easing.overshoot: 0.92 }
            }
        }
    }
    onJellyEnabledChanged: if (!jellyEnabled) { pressMotion.complete(); glideMotion.complete() }
}

