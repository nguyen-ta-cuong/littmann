import SwiftUI

/// The timetable of 2.0, with a dot for each minute.
struct MinuteStrip: View {
    let minutes: [Int]

    var body: some View {
        HStack(spacing: 2) {
            ForEach(minutes, id: \.self) { minute in
                VStack {
                    Text("\(minute)")
                    MinuteDot(isNext: minute == minutes.first)
                }
            }
        }
    }
}

struct MinuteDot: View {
    let isNext: Bool

    var body: some View {
        Circle().fill(isNext ? .orange : .gray)
    }
}
