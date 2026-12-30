import SwiftUI

struct CrossingRow: View {
    let crossing: Crossing

    var body: some View {
        LabeledContent(crossing.pier, value: "\(crossing.minutes) min")
            .foregroundStyle(crossing.isLate ? .orange : .primary)
    }
}
