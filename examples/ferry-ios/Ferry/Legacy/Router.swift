import UIKit

final class Router: NSObject {
    /// A server can say what a button does, so nobody who reads the code sees which of these are in use.
    func open(name: String) {
        perform(Selector(name))
    }

    @objc func openHelp() {
        print("help")
    }

    @objc func openLostProperty() {
        print("lost property")
    }
}
