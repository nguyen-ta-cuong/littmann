/// One ferry from here to another pier.
struct Crossing: Identifiable {
    static let today = [
        Crossing(id: 1, pier: "North Pier", minutes: 4, isLate: false),
        Crossing(id: 2, pier: "Lighthouse", minutes: 11, isLate: true),
        Crossing(id: 3, pier: "Old Harbor", minutes: 26, isLate: false),
    ]

    let id: Int
    let pier: String
    let minutes: Int
    let isLate: Bool
}
