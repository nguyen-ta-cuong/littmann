import UIKit

/// Replaced by the wallet in 2.1.
final class LegacyTicketViewController: UIViewController {
    private let headline = UILabel()
    private var fares: [String] = []

    override func viewDidLoad() {
        super.viewDidLoad()
        view.addSubview(headline)
        fares = LegacyFareLoader().load()
        headline.text = fares.joined(separator: ", ")
    }
}

struct LegacyFareLoader {
    func load() -> [String] {
        guard let url = Bundle.main.url(forResource: "fares", withExtension: "json") else { return [] }
        return (try? JSONDecoder().decode([String].self, from: Data(contentsOf: url))) ?? []
    }
}
