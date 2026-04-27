import sys
from PyQt5.QtWidgets import QApplication
from gui import VOGUI


def main():
    app = QApplication(sys.argv)
    window = VOGUI()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
