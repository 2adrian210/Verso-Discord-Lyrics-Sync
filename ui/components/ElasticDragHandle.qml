import QtQuick

Item {
    id: handle
    objectName: "elasticDragHandle"
    z: 20
    property Item target
    readonly property bool active: drag.active

    function updatePull() {
        if (!target || !drag.active) return
        // Scene coordinates stay stable while the panel itself is being stretched and translated.
        target.pullTo(drag.centroid.scenePosition.x - drag.centroid.scenePressPosition.x,
                      drag.centroid.scenePosition.y - drag.centroid.scenePressPosition.y)
    }
    DragHandler {
        id: drag
        target: null
        acceptedButtons: Qt.LeftButton
        dragThreshold: 14
        grabPermissions: PointerHandler.CanTakeOverFromAnything | PointerHandler.ApprovesTakeOverByAnything
        onActiveTranslationChanged: handle.updatePull()
        onActiveChanged: {
            if (active) {
                if (handle.target) handle.target.beginPull(handle.target.mapFromItem(null, centroid.scenePressPosition.x, centroid.scenePressPosition.y))
                handle.updatePull()
            }
            else if (handle.target) handle.target.releasePull()
        }
        onCanceled: if (handle.target) handle.target.releasePull()
    }
    onVisibleChanged: if (!visible && target) target.releasePull()
    onEnabledChanged: if (!enabled && target) target.releasePull()
}
