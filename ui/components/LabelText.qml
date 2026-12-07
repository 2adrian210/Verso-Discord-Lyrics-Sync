import QtQuick

Text {
    color: AppTheme.text
    // A one-pixel dark shadow keeps the ink legible over clear glass and bright wallpapers.
    style: Text.Raised
    styleColor: AppTheme.darkText ? "#28ffffff" : "#a5000000"
}
