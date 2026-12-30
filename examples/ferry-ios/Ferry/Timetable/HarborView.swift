import SwiftUI

struct HarborView: View {
    var body: some View {
        NavigationStack {
            List(Crossing.today) { crossing in
                CrossingRow(crossing: crossing)
            }
            .navigationTitle("Harbor")
            .toolbar {
                Button("Help") { Router().open(name: "openHelp") }
            }
            .safeAreaInset(edge: .bottom) {
                Image("harbor-panorama")
            }
        }
    }

    /// The first design had this in the corner.
    private func pierBadge(for crossing: Crossing, compact: Bool) -> some View {
        ZStack {
            Circle().fill(crossing.isLate ? .orange : .gray)
            Text(crossing.pier).font(compact ? .caption2 : .caption)
        }
        .frame(width: compact ? 24 : 32)
    }
}
