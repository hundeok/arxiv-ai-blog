import Charts
import SwiftUI

struct InsightsView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    @State private var selectedWeekIndex = 0
    @State private var selectedShowdownIndex = 0

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        NavigationStack {
            ZStack {
                palette.paper.ignoresSafeArea()

                VStack(spacing: 0) {
                    HStack {
                        VStack(alignment: .leading, spacing: 1) {
                            Text("RESEARCH RADAR")
                                .font(.system(size: 10, weight: .bold, design: .monospaced))
                                .foregroundStyle(palette.indigo)
                            Text("인사이트 & 주간 브리핑")
                                .font(.system(size: 20, weight: .heavy))
                                .tracking(-0.5)
                                .foregroundStyle(palette.ink)
                        }
                        Spacer()
                        HeaderIconButton(
                            icon: colorScheme == .dark ? "sun.max.fill" : "moon.stars.fill",
                            palette: palette
                        ) {
                            store.toggleTheme(currentScheme: colorScheme)
                        }
                    }
                    .padding(.horizontal, 16)
                    .padding(.vertical, 10)
                    .background(palette.paper.opacity(0.96))
                    .overlay(alignment: .bottom) {
                        Rectangle().fill(palette.subtleBorder).frame(height: 0.8)
                    }

                    ScrollViewReader { scrollProxy in
                        ScrollView {
                            VStack(alignment: .leading, spacing: 16) {
                                Color.clear.frame(height: 0).id("INSIGHTS_TOP")
                                weeklyBriefingSection
                                if let showdown = store.showdowns[safe: selectedShowdownIndex] ?? store.showdowns.first {
                                    paperShowdownSection(showdown)
                                }

                                if let insights = store.insights {
                                    if let perf = insights.performance {
                                        performanceCard(perf)
                                    }
                                    monthlyVelocityCard(insights.monthlyVelocity)
                                    topicMomentumCard(insights.topicDistribution)
                                    hotKeywordsCard(insights.hotKeywords)
                                    editorialPicksCard(insights.editorialPicks)
                                } else {
                                    ProgressView("인사이트 불러오는 중…")
                                        .frame(maxWidth: .infinity)
                                        .padding(.vertical, 48)
                                }

                                Color.clear.frame(height: 86)
                            }
                            .padding(.horizontal, 16)
                            .padding(.top, 12)
                            .readableContainer()
                        }
                        .refreshable {
                            DeskHaptics.light()
                            await store.refreshAll()
                        }
                        .onChange(of: store.insightsScrollTopTick) { _, _ in
                            withAnimation(.easeOut(duration: 0.28)) {
                                scrollProxy.scrollTo("INSIGHTS_TOP", anchor: .top)
                            }
                        }
                    }
                }
            }
            .hideNavBarOnIOS()
            .navigationDestination(for: PaperMetadata.self) { paper in
                PaperDetailView(paper: paper)
            }
        }
    }

    // MARK: - Weekly AI Briefing

    private var weeklyBriefingSection: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Label("WEEKLY BRIEFING", systemImage: "sparkles")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .padding(.horizontal, 10)
                    .padding(.vertical, 5)
                    .background(palette.yellow)
                    .foregroundStyle(palette.onAccent)
                    .clipShape(Capsule())
                Spacer()
                if store.briefings.count > 1 {
                    Menu {
                        ForEach(Array(store.briefings.enumerated()), id: \.offset) { idx, b in
                            Button(b.weekId) { selectedWeekIndex = idx }
                        }
                    } label: {
                        Label(store.briefings[safe: selectedWeekIndex]?.weekId ?? "", systemImage: "chevron.down")
                            .font(.system(.caption, design: .monospaced).weight(.bold))
                    }
                }
            }

            if let briefing = store.briefings[safe: selectedWeekIndex] {
                VStack(alignment: .leading, spacing: 2) {
                    Text("\(briefing.weekId) · 발행 \(DeskDateFormat.kstShort(briefing.generatedAt)) · 매주 월요일 자동 발행")
                        .font(.system(.caption2, design: .monospaced).weight(.bold))
                        .foregroundStyle(palette.indigo)
                    Text("수록 논문 \(briefing.periodStart) ~ \(briefing.periodEnd) · 대표 \(briefing.paperCount)편")
                        .font(.system(.caption2, design: .monospaced))
                        .foregroundStyle(palette.muted)
                }

                Text(briefing.headline)
                    .font(.title3.weight(.heavy))
                    .foregroundStyle(palette.ink)

                Text(briefing.deck)
                    .font(.subheadline)
                    .foregroundStyle(palette.muted)
                    .lineSpacing(4)

                ForEach(Array(briefing.themes.enumerated()), id: \.offset) { idx, theme in
                    VStack(alignment: .leading, spacing: 8) {
                        Text("TREND 0\(idx + 1)")
                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                            .foregroundStyle(palette.scheme == .dark ? palette.yellow : Color(hex: 0x5949B4))
                        Text(theme.title)
                            .font(.headline.weight(.bold))
                            .foregroundStyle(palette.ink)
                        Text(theme.summary)
                            .font(.subheadline)
                            .foregroundStyle(palette.ink.opacity(0.88))
                            .lineSpacing(3)

                        ForEach(theme.paperIds, id: \.self) { pid in
                            if let target = store.paper(by: pid) {
                                NavigationLink(value: target) {
                                    HStack {
                                        Text(target.koreanTitle)
                                            .font(.caption.weight(.bold))
                                            .lineLimit(2)
                                            .multilineTextAlignment(.leading)
                                        Spacer()
                                        Image(systemName: "arrow.up.right")
                                            .font(.caption2)
                                    }
                                    .padding(9)
                                    .background(palette.card)
                                    .foregroundStyle(palette.ink)
                                    .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                                    .overlay(
                                        RoundedRectangle(cornerRadius: 8, style: .continuous)
                                            .stroke(palette.subtleBorder, lineWidth: 1)
                                    )
                                }
                                .buttonStyle(.plain)
                            }
                        }
                    }
                    .padding(13)
                    .background(palette.elevated)
                    .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }

                if !briefing.mustReads.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("EDITOR'S MUST-READS")
                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                            .foregroundStyle(palette.muted)
                        ForEach(Array(briefing.mustReads.enumerated()), id: \.offset) { idx, pick in
                            if let target = store.paper(by: pick.paperId) {
                                NavigationLink(value: target) {
                                    VStack(alignment: .leading, spacing: 4) {
                                        Text("0\(idx + 1) · \(target.topic)")
                                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                                            .foregroundStyle(palette.onAccent.opacity(0.75))
                                        Text(target.koreanTitle)
                                            .font(.subheadline.weight(.heavy))
                                            .foregroundStyle(palette.onAccent)
                                        Text(pick.why)
                                            .font(.caption)
                                            .foregroundStyle(palette.onAccent.opacity(0.9))
                                    }
                                    .frame(maxWidth: .infinity, alignment: .leading)
                                    .padding(12)
                                    .background(palette.mint)
                                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                                }
                                .buttonStyle(.plain)
                            }
                        }
                    }
                }

                if !briefing.outlook.isEmpty {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("실무 시사점")
                            .font(.caption.weight(.heavy))
                            .foregroundStyle(palette.coral)
                        Text(briefing.outlook)
                            .font(.subheadline)
                            .foregroundStyle(palette.ink)
                            .lineSpacing(3)
                    }
                    .padding(12)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(palette.elevated)
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                }
            } else {
                Text("주간 브리핑을 불러오는 중입니다.")
                    .font(.subheadline)
                    .foregroundStyle(palette.muted)
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    // MARK: - AI Paper VS Showdown

    private func paperShowdownSection(_ showdown: PaperShowdown) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Label("논문 대조 분석 · \(showdown.topic)", systemImage: "arrow.left.arrow.right")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .padding(.horizontal, 10)
                    .padding(.vertical, 5)
                    .background(palette.coral)
                    .foregroundStyle(palette.onAccent)
                    .clipShape(Capsule())
                Spacer()
                if store.showdowns.count > 1 {
                    Menu {
                        ForEach(Array(store.showdowns.enumerated()), id: \.offset) { idx, item in
                            Button("#\(store.showdowns.count - idx) · \(item.topic)") {
                                selectedShowdownIndex = idx
                            }
                        }
                    } label: {
                        Label("#\(store.showdowns.count - selectedShowdownIndex)/\(store.showdowns.count)", systemImage: "chevron.down")
                            .font(.system(.caption, design: .monospaced).weight(.bold))
                            .foregroundStyle(palette.indigo)
                    }
                } else {
                    Text("매주 화/금 발행")
                        .font(.system(.caption2, design: .monospaced))
                        .foregroundStyle(palette.muted)
                }
            }

            Text(showdown.title)
                .font(.title3.weight(.heavy))
                .foregroundStyle(palette.ink)

            if !showdown.question.isEmpty {
                Text("Q. \(showdown.question)")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(palette.indigo)
            }

            VStack(spacing: 10) {
                showdownContenderBox(label: "PAPER A", title: showdown.paperATitle, pitch: showdown.paperAPitch, paperId: showdown.paperAId, tint: palette.blue)
                showdownContenderBox(label: "PAPER B", title: showdown.paperBTitle, pitch: showdown.paperBPitch, paperId: showdown.paperBId, tint: palette.coral)
            }

            ForEach(showdown.matrix) { row in
                VStack(alignment: .leading, spacing: 6) {
                    Text(row.criterion)
                        .font(.caption.weight(.heavy))
                        .foregroundStyle(palette.indigo)
                    Text("A · \(row.paperA)")
                        .font(.caption)
                        .foregroundStyle(palette.ink)
                    Text("B · \(row.paperB)")
                        .font(.caption)
                        .foregroundStyle(palette.ink.opacity(0.85))
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(11)
                .background(palette.elevated)
                .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
            }

            VStack(alignment: .leading, spacing: 8) {
                VStack(alignment: .leading, spacing: 3) {
                    Text("✅ PAPER A를 선택할 팀")
                        .font(.caption.weight(.heavy))
                    Text(showdown.verdictA)
                        .font(.caption)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(11)
                .background(palette.blue)
                .foregroundStyle(palette.onAccent)
                .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))

                VStack(alignment: .leading, spacing: 3) {
                    Text("✅ PAPER B를 선택할 팀")
                        .font(.caption.weight(.heavy))
                    Text(showdown.verdictB)
                        .font(.caption)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(11)
                .background(palette.mint)
                .foregroundStyle(palette.onAccent)
                .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
            }

            if !showdown.synthesis.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    Text("에디터 종합 판정")
                        .font(.caption.weight(.heavy))
                        .foregroundStyle(palette.coral)
                    Text(showdown.synthesis)
                        .font(.subheadline)
                        .foregroundStyle(palette.ink)
                        .lineSpacing(3)
                }
                .padding(12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(palette.elevated)
                .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    private func showdownContenderBox(label: String, title: String, pitch: String, paperId: String, tint: Color) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(label)
                .font(.system(.caption2, design: .monospaced).weight(.bold))
                .padding(.horizontal, 7)
                .padding(.vertical, 2)
                .background(tint)
                .foregroundStyle(palette.onAccent)
                .clipShape(Capsule())
            Text(title)
                .font(.subheadline.weight(.heavy))
                .foregroundStyle(palette.ink)
            Text(pitch)
                .font(.caption)
                .foregroundStyle(palette.muted)
                .lineSpacing(2)
            if let target = store.paper(by: paperId) {
                NavigationLink(value: target) {
                    HStack(spacing: 4) {
                        Text("\(label) 전문 보기")
                        Image(systemName: "arrow.up.right")
                    }
                    .font(.caption.weight(.bold))
                    .foregroundStyle(palette.indigo)
                    .padding(.top, 2)
                }
                .buttonStyle(.plain)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(palette.elevated)
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
    }

    // MARK: - GA4 & Search Console Performance Card

    private func performanceCard(_ perf: PerformanceInsights) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("READER & SEARCH SIGNALS (\(perf.windowDays)D)")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.muted)
                Spacer()
                Text(perf.sourceLabel)
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(perf.gaReady && perf.searchReady ? palette.healthy : palette.muted)
            }

            HStack(spacing: 10) {
                kpiBox(perf.gaReady ? "\(perf.site28d.pageViews)" : "—", "페이지뷰")
                kpiBox(perf.gaReady ? String(format: "%.0f%%", perf.site28d.engagementRatePct) : "—", "참여율")
                kpiBox(perf.searchReady ? "\(perf.site28d.searchClicks)" : "—", "검색 클릭")
                kpiBox(perf.searchReady ? "\(perf.site28d.searchImpressions)" : "—", "검색 노출")
            }

            if !perf.popularPapers.isEmpty {
                Text("최근 \(perf.windowDays)일 독자 관심 Top 5")
                    .font(.caption.weight(.bold))
                    .foregroundStyle(palette.muted)
                    .padding(.top, 2)

                ForEach(perf.popularPapers) { pop in
                    if let target = store.paper(by: pop.id) {
                        NavigationLink(value: target) {
                            HStack {
                                VStack(alignment: .leading, spacing: 3) {
                                    Text(perf.summary(for: pop))
                                        .font(.system(.caption2, design: .monospaced))
                                        .foregroundStyle(palette.muted)
                                    Text(pop.title)
                                        .font(.subheadline.weight(.bold))
                                        .foregroundStyle(palette.ink)
                                        .lineLimit(2)
                                        .multilineTextAlignment(.leading)
                                }
                                Spacer()
                                Image(systemName: "chevron.right")
                                    .font(.caption)
                                    .foregroundStyle(palette.muted)
                            }
                            .padding(10)
                            .background(palette.elevated)
                            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    private func kpiBox(_ value: String, _ label: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(value)
                .font(.system(.headline, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.ink)
            Text(label)
                .font(.caption2)
                .foregroundStyle(palette.muted)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(10)
        .background(palette.elevated)
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
    }

    // MARK: - Swift Charts Monthly Velocity

    private func monthlyVelocityCard(_ data: [MonthlyVelocity]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("MONTHLY VELOCITY")
                .font(.system(.caption2, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.muted)
            Text("월별 논문 발행 추이")
                .font(.headline.weight(.heavy))
                .foregroundStyle(palette.ink)

            Chart(data) { item in
                BarMark(
                    x: .value("월", String(item.month.dropFirst(2))),
                    y: .value("편수", item.count)
                )
                .foregroundStyle(palette.blue)
                .cornerRadius(6)
                .annotation(position: .top) {
                    Text("\(item.count)")
                        .font(.system(size: 10, weight: .bold, design: .monospaced))
                        .foregroundStyle(palette.muted)
                }
            }
            .frame(height: 170)
        }
        .padding(16)
        .editorialCard(palette)
    }

    // MARK: - Topic Momentum

    private func topicMomentumCard(_ topics: [TopicMomentum]) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("TOPIC MOMENTUM")
                .font(.system(.caption2, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.muted)
            Text("주제 비중 & 최근 흐름")
                .font(.headline.weight(.heavy))
                .foregroundStyle(palette.ink)
            Text("누적 분포 · 증감은 원문 발표일 기준 최근 30일과 직전 30일의 비중 차이입니다. 표본 부족 시 생략합니다.")
                .font(.caption)
                .foregroundStyle(palette.muted)

            ForEach(topics.prefix(8)) { item in
                Button {
                    store.jumpToTopic(item.topic)
                } label: {
                    VStack(alignment: .leading, spacing: 5) {
                        HStack {
                            Text(item.topic)
                                .font(.subheadline.weight(.bold))
                                .foregroundStyle(palette.ink)
                            Spacer()
                            Text("\(item.count)편 (\(String(format: "%.1f", item.sharePct))%)")
                                .font(.system(.caption2, design: .monospaced))
                                .foregroundStyle(palette.muted)
                            if let delta = item.periodDeltaPct, delta != 0 {
                                Text(String(format: "%+.1f%%p", delta))
                                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                                    .foregroundStyle(delta > 0 ? palette.healthy : palette.coral)
                            }
                        }
                        ZStack(alignment: .leading) {
                            Capsule().fill(palette.elevated)
                            Capsule()
                                .fill(palette.yellow)
                                .scaleEffect(x: max(0.04, min(1.0, item.sharePct / 100.0)), y: 1.0, anchor: .leading)
                        }
                        .frame(height: 8)
                    }
                }
                .buttonStyle(.plain)
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    // MARK: - Hot Keywords

    private func hotKeywordsCard(_ keywords: [HotKeyword]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("EMERGING KEYWORDS")
                .font(.system(.caption2, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.muted)
            Text("최근 급상승 키워드")
                .font(.headline.weight(.heavy))
                .foregroundStyle(palette.ink)

            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(keywords) { kw in
                        Button {
                            store.jumpToKeyword(kw.keyword)
                        } label: {
                            HStack(spacing: 4) {
                                Text("#\(kw.keyword)")
                                    .font(.system(.caption, design: .monospaced).weight(.bold))
                                Text("\(kw.count)")
                                    .font(.system(.caption2, design: .monospaced))
                                    .opacity(0.65)
                            }
                            .padding(.horizontal, 11)
                            .padding(.vertical, 7)
                            .background(palette.elevated)
                            .foregroundStyle(palette.ink)
                            .clipShape(Capsule())
                            .overlay(Capsule().stroke(palette.subtleBorder, lineWidth: 1))
                        }
                    }
                }
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    // MARK: - Editorial Picks

    private func editorialPicksCard(_ picks: [EditorialPick]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("CURATED CANDIDATES")
                .font(.system(.caption2, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.muted)
            Text("주제별 핵심 후보")
                .font(.headline.weight(.heavy))
                .foregroundStyle(palette.ink)

            ForEach(picks.prefix(6)) { pick in
                if let target = store.paper(by: pick.id) {
                    NavigationLink(value: target) {
                        HStack {
                            VStack(alignment: .leading, spacing: 3) {
                                Text(pick.reasons.prefix(3).joined(separator: " · "))
                                    .font(.system(.caption2, design: .monospaced))
                                    .foregroundStyle(palette.muted)
                                Text(pick.title)
                                    .font(.subheadline.weight(.bold))
                                    .foregroundStyle(palette.ink)
                                    .lineLimit(2)
                                    .multilineTextAlignment(.leading)
                            }
                            Spacer()
                            Image(systemName: "arrow.up.right")
                                .font(.caption)
                                .foregroundStyle(palette.muted)
                        }
                        .padding(11)
                        .background(palette.elevated)
                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    }
                    .buttonStyle(.plain)
                }
            }
        }
        .padding(16)
        .editorialCard(palette)
    }
}

private extension Array {
    subscript(safe index: Int) -> Element? {
        indices.contains(index) ? self[index] : nil
    }
}
