import QtQuick
import QtQuick.Controls

TextField {
    id: field
    property bool preserveNativeDrag: true
    height: 44
    color: AppTheme.text
    font.pixelSize: 12
    font.family: "DM Sans"
    selectByMouse: true
    leftPadding: 13; rightPadding: 13
    placeholderTextColor: AppTheme.muted
    background: Rectangle { radius: 13; color: AppTheme.input; border.color: field.activeFocus ? AppTheme.accent : AppTheme.stroke }
}
