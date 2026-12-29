import SwiftUI

enum LabStudioTab: String, CaseIterable, Identifiable {
    case best = "필독 베스트"
    case code = "코드 랩"
    case lineage = "기술 계보"
    case glossary = "개념 도감"
    case dossier = "특집호"

    var id: String { rawValue }
    var icon: String {
        switch self {
        case .best: return "trophy"
        case .code: return "chevron.left.forwardslash.chevron.right"
        case .lineage: return "point.topleft.down.curvedto.point.bottomright.up"
        case .glossary: return "book.closed"
        case .dossier: return "newspaper"
        }
    }
}

struct ResearchLabView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    @State private var studio: LabStudioTab = .best
    @State private var bestTopic: String = "전체 Top 20"
    @State private var codeTopic: String = "전체"
    @State private var lineageInstMode = false
    @State private var selectedLineageTopic: String?
    @State private var glossaryQuery = ""
    @State private var selectedDossierIndex = 0
    @State private var safariItem: IdentifiableURL?

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        NavigationStack {
            ZStack {
                palette.paper.ignoresSafeArea()

                VStack(spacing: 0) {
                    HStack {
                        VStack(alignment: .leading, spacing: 1) {
                            Text("RESEARCH LAB · 5-IN-1 STUDIO")
                                .font(.system(size: 10, weight: .bold, design: .monospaced))
                                .foregroundStyle(palette.indigo)
                            Text("리서치 랩")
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

                    // 4-Studio Pill Switcher
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            ForEach(LabStudioTab.allCases) { tab in
                                let active = studio == tab
                                Button {
                                    DeskHaptics.soft()
                                    studio = tab
                                } label: {
                                    HStack(spacing: 5) {
                                        Image(systemName: tab.icon)
                                            .font(.system(size: 11.5, weight: .bold))
                                        Text(tab.rawValue)
                                            .font(.system(size: 12.5, weight: .bold))
                                    }
                                    .padding(.horizontal, 13)
                                    .padding(.vertical, 8)
                                    .background(active ? palette.yellow : palette.card)
                                    .foregroundStyle(active ? palette.onAccent : palette.ink)
                                    .clipShape(Capsule())
                                    .overlay(Capsule().stroke(active ? palette.strongBorder : palette.border, lineWidth: 1))
                                }
                                .buttonStyle(.plain)
                            }
                        }
                        .padding(.horizontal, 16)
                        .padding(.vertical, 10)
                    }

                    ScrollViewReader { scrollProxy in
                        ScrollView {
                            VStack(alignment: .leading, spacing: 14) {
                                Color.clear.frame(height: 0).id("LAB_TOP")

                                switch studio {
                                case .best:
                                    bestPapersView
                                case .code:
                                    codeLabView
                                case .lineage:
                                    lineageView
                                case .glossary:
                                    glossaryView
                                case .dossier:
                                    dossierView
                                }

                                Color.clear.frame(height: 86)
                            }
                            .padding(.horizontal, 16)
                            .padding(.top, 4)
                            .readableContainer()
                        }
                        .refreshable {
                            DeskHaptics.light()
                            await store.refreshAll()
                        }
                        .onChange(of: store.labScrollTopTick) { _, _ in
                            withAnimation(.easeOut(duration: 0.28)) {
                                scrollProxy.scrollTo("LAB_TOP", anchor: .top)
                            }
                        }
                    }
                }
            }
            .hideNavBarOnIOS()
            .navigationDestination(for: PaperMetadata.self) { paper in
                PaperDetailView(paper: paper)
            }
            .sheet(item: $safariItem) { item in
                SafariSheet(url: item.url).ignoresSafeArea()
            }
        }
    }

    // MARK: - 0. Hall of Fame Best Top 20

    private var bestPapersView: some View {
        let best = store.researchLab?.bestPapers
        let overall = best?.overall ?? []
        let byTopic = best?.byTopic ?? []
        let activeEntries: [BestPaperEntry] = {
            if bestTopic == "전체 Top 20" { return overall }
            return byTopic.first(where: { $0.topic == bestTopic })?.items ?? overall
        }()

        return VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 4) {
                Text("HALL OF FAME · QUALITY + CODE + LAB + FIGURE")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.indigo)
                Text("품질·코드 공개·기관·아키텍처 도식 기반으로 엄선한 분야별 필독 논문입니다.")
                    .font(.caption)
                    .foregroundStyle(palette.muted)
            }

            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 6) {
                    labFilterChip(title: "전체 Top 20", count: overall.count, active: bestTopic == "전체 Top 20") {
                        bestTopic = "전체 Top 20"
                    }
                    ForEach(byTopic) { grp in
                        labFilterChip(title: grp.topic, count: grp.items.count, active: bestTopic == grp.topic) {
                            bestTopic = grp.topic
                        }
                    }
                }
            }

            if activeEntries.isEmpty {
                Text("필독 베스트 큐레이션을 불러오는 중입니다…")
                    .font(.subheadline)
                    .foregroundStyle(palette.muted)
                    .frame(maxWidth: .infinity)
                    .padding(28)
                    .editorialCard(palette)
            } else {
                ForEach(activeEntries) { entry in
                    if let paper = store.paper(by: entry.id) {
                        VStack(alignment: .leading, spacing: 8) {
                            HStack(spacing: 6) {
                                Text("#\(String(format: "%02d", entry.rank))")
                                    .font(.system(.caption2, design: .monospaced).weight(.black))
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 3)
                                    .background(entry.rank == 1 ? palette.yellow : (entry.rank <= 3 ? palette.mint : palette.elevated))
                                    .foregroundStyle(entry.rank <= 3 ? palette.onAccent : palette.ink)
                                    .clipShape(Capsule())
                                Text(paper.topic)
                                    .font(.system(size: 10.5, weight: .bold))
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 3)
                                    .background(palette.elevated)
                                    .foregroundStyle(palette.ink)
                                    .clipShape(Capsule())
                                Spacer()
                                Text(paper.published)
                                    .font(.system(.caption2, design: .monospaced))
                                    .foregroundStyle(palette.muted)
                            }

                            Text(paper.koreanTitle)
                                .font(.subheadline.weight(.heavy))
                                .foregroundStyle(palette.ink)

                            Text(paper.koreanSubtitle)
                                .font(.caption)
                                .foregroundStyle(palette.muted)
                                .lineLimit(2)

                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 5) {
                                    ForEach(entry.reasons, id: \.self) { reason in
                                        Text(reason)
                                            .font(.system(size: 10, weight: .bold, design: .monospaced))
                                            .padding(.horizontal, 7)
                                            .padding(.vertical, 3)
                                            .background(palette.elevated)
                                            .foregroundStyle(palette.ink)
                                            .clipShape(Capsule())
                                    }
                                }
                            }

                            HStack(spacing: 8) {
                                if let gh = paper.githubURL {
                                    Button {
                                        DeskExternalLink.open(gh, sheet: $safariItem)
                                    } label: {
                                        Text("🐙 코드 ↗")
                                            .font(.caption.weight(.bold))
                                            .frame(maxWidth: .infinity)
                                            .padding(.vertical, 8)
                                            .background(palette.mint)
                                            .foregroundStyle(palette.onAccent)
                                            .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                                    }
                                    .buttonStyle(.plain)
                                }
                                NavigationLink(value: paper) {
                                    Text("해설 읽기 →")
                                        .font(.caption.weight(.bold))
                                        .frame(maxWidth: .infinity)
                                        .padding(.vertical, 8)
                                        .background(palette.yellow)
                                        .foregroundStyle(palette.onAccent)
                                        .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                                }
                                .buttonStyle(.plain)
                            }
                        }
                        .padding(14)
                        .editorialCard(palette)
                    }
                }
            }
        }
    }

    // MARK: - 1. Open Code Lab

    private var codeLabView: some View {
        let codeIds = store.researchLab?.codeLab.paperIds ?? store.papers.filter { $0.githubURL != nil }.map(\.id)
        let allCodePapers = codeIds.compactMap { store.paper(by: $0) }
        let filtered = codeTopic == "전체" ? allCodePapers : allCodePapers.filter { $0.topic == codeTopic || $0.tags.contains(codeTopic) }

        return VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 4) {
                Text("OPEN CODE LAB · \(allCodePapers.count)편")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.indigo)
                Text("GitHub 코드가 공개된 최신 AI 연구를 실무 관점으로 모아봅니다.")
                    .font(.caption)
                    .foregroundStyle(palette.muted)
            }

            if let topics = store.researchLab?.codeLab.topics, !topics.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) {
                        labFilterChip(title: "전체", count: allCodePapers.count, active: codeTopic == "전체") {
                            codeTopic = "전체"
                        }
                        ForEach(topics.prefix(7)) { t in
                            labFilterChip(title: t.topic, count: t.count, active: codeTopic == t.topic) {
                                codeTopic = t.topic
                            }
                        }
                    }
                }
            }

            ForEach(filtered.prefix(24)) { paper in
                VStack(alignment: .leading, spacing: 8) {
                    HStack(spacing: 6) {
                        Text(paper.topic)
                            .font(.system(size: 10.5, weight: .bold))
                            .padding(.horizontal, 8)
                            .padding(.vertical, 3)
                            .background(palette.yellow)
                            .foregroundStyle(palette.onAccent)
                            .clipShape(Capsule())
                        if let inst = paper.institution {
                            Text("🏛 \(inst)")
                                .font(.system(size: 10.5, weight: .bold))
                                .padding(.horizontal, 8)
                                .padding(.vertical, 3)
                                .background(palette.blue)
                                .foregroundStyle(palette.onAccent)
                                .clipShape(Capsule())
                        }
                        Spacer()
                        Text(paper.published)
                            .font(.system(.caption2, design: .monospaced))
                            .foregroundStyle(palette.muted)
                    }

                    Text(paper.koreanTitle)
                        .font(.subheadline.weight(.heavy))
                        .foregroundStyle(palette.ink)

                    Text(paper.lens?.eng ?? paper.koreanSubtitle)
                        .font(.caption)
                        .foregroundStyle(palette.muted)
                        .lineLimit(2)

                    HStack(spacing: 8) {
                        if let gh = paper.githubURL {
                            Button {
                                DeskExternalLink.open(gh, sheet: $safariItem)
                            } label: {
                                Text("🐙 GitHub 코드 ↗")
                                    .font(.caption.weight(.bold))
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 8)
                                    .background(palette.mint)
                                    .foregroundStyle(palette.onAccent)
                                    .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                            }
                            .buttonStyle(.plain)
                        }
                        NavigationLink(value: paper) {
                            Text("해설 읽기 →")
                                .font(.caption.weight(.bold))
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 8)
                                .background(palette.elevated)
                                .foregroundStyle(palette.ink)
                                .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                        }
                        .buttonStyle(.plain)
                    }
                }
                .padding(14)
                .editorialCard(palette)
            }
        }
    }

    // MARK: - 2. Tech Lineage & Institution Tracker

    private var lineageView: some View {
        let topics = store.researchLab?.lineage.byTopic ?? []
        let insts = store.researchLab?.lineage.byInstitution ?? []
        let activeTopic = topics.first(where: { $0.topic == selectedLineageTopic }) ?? topics.first

        return VStack(alignment: .leading, spacing: 12) {
            Picker("계보 모드", selection: $lineageInstMode) {
                Text("분야별 연표").tag(false)
                Text("주요 연구소 (\(insts.count))").tag(true)
            }
            .pickerStyle(.segmented)

            if !lineageInstMode {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) {
                        ForEach(topics) { t in
                            labFilterChip(title: t.topic, count: t.total, active: activeTopic?.topic == t.topic) {
                                selectedLineageTopic = t.topic
                            }
                        }
                    }
                }

                if let activeTopic {
                    ForEach(activeTopic.months) { bucket in
                        VStack(alignment: .leading, spacing: 8) {
                            HStack {
                                Text(bucket.month)
                                    .font(.system(.subheadline, design: .monospaced).weight(.heavy))
                                    .foregroundStyle(palette.indigo)
                                Spacer()
                                Text("\(bucket.count)편 발행")
                                    .font(.system(.caption2, design: .monospaced))
                                    .foregroundStyle(palette.muted)
                            }
                            ForEach(bucket.paperIds, id: \.self) { pid in
                                if let target = store.paper(by: pid) {
                                    NavigationLink(value: target) {
                                        HStack {
                                            VStack(alignment: .leading, spacing: 3) {
                                                Text(target.koreanTitle)
                                                    .font(.subheadline.weight(.bold))
                                                    .foregroundStyle(palette.ink)
                                                    .multilineTextAlignment(.leading)
                                                Text(target.published + (target.institution.map { " · 🏛 \($0)" } ?? ""))
                                                    .font(.system(.caption2, design: .monospaced))
                                                    .foregroundStyle(palette.muted)
                                            }
                                            Spacer()
                                            Image(systemName: "chevron.right")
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
                        .padding(14)
                        .editorialCard(palette)
                    }
                }
            } else {
                ForEach(insts) { inst in
                    VStack(alignment: .leading, spacing: 8) {
                        HStack {
                            Text("🏛 \(inst.institution)")
                                .font(.headline.weight(.heavy))
                                .foregroundStyle(palette.ink)
                            Spacer()
                            Text("\(inst.count)편")
                                .font(.system(.caption, design: .monospaced).weight(.bold))
                                .padding(.horizontal, 8)
                                .padding(.vertical, 3)
                                .background(palette.yellow)
                                .foregroundStyle(palette.onAccent)
                                .clipShape(Capsule())
                        }
                        ForEach(inst.paperIds.prefix(4), id: \.self) { pid in
                            if let target = store.paper(by: pid) {
                                NavigationLink(value: target) {
                                    HStack {
                                        Text(target.koreanTitle)
                                            .font(.caption.weight(.bold))
                                            .foregroundStyle(palette.ink)
                                            .lineLimit(2)
                                            .multilineTextAlignment(.leading)
                                        Spacer()
                                        Image(systemName: "arrow.up.right")
                                            .font(.caption2)
                                            .foregroundStyle(palette.muted)
                                    }
                                    .padding(10)
                                    .background(palette.elevated)
                                    .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                                }
                                .buttonStyle(.plain)
                            }
                        }
                    }
                    .padding(14)
                    .editorialCard(palette)
                }
            }
        }
    }

    // MARK: - 3. Living AI Glossary

    private var glossaryView: some View {
        let allTerms = store.researchLab?.glossary ?? []
        let q = glossaryQuery.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let filtered = q.isEmpty ? allTerms : allTerms.filter {
            $0.term.lowercased().contains(q)
                || $0.koreanName.lowercased().contains(q)
                || $0.definition.lowercased().contains(q)
                || $0.category.lowercased().contains(q)
        }

        return VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 8) {
                Image(systemName: "magnifyingglass")
                    .foregroundStyle(palette.muted)
                TextField("개념 검색 (예: GRPO, RAG, World Model...)", text: $glossaryQuery)
                    .font(.subheadline)
                    .autocorrectionDisabled()
            }
            .padding(.horizontal, 13)
            .padding(.vertical, 10)
            .background(palette.card)
            .clipShape(Capsule())
            .overlay(Capsule().stroke(palette.border, lineWidth: 1))

            ForEach(filtered) { item in
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text(item.category)
                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                            .padding(.horizontal, 8)
                            .padding(.vertical, 3)
                            .background(palette.elevated)
                            .clipShape(Capsule())
                        Spacer()
                        if item.momentum == "rising" {
                            Text("🔥 급상승")
                                .font(.caption2.weight(.bold))
                                .padding(.horizontal, 7)
                                .padding(.vertical, 2)
                                .background(palette.coral)
                                .foregroundStyle(palette.onAccent)
                                .clipShape(Capsule())
                        }
                        Text("\(item.count)편")
                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                            .foregroundStyle(palette.muted)
                    }

                    Text(item.term)
                        .font(.headline.weight(.heavy))
                        .foregroundStyle(palette.ink)
                    Text(item.koreanName)
                        .font(.caption.weight(.bold))
                        .foregroundStyle(palette.indigo)
                    Text(item.definition)
                        .font(.caption)
                        .foregroundStyle(palette.ink.opacity(0.88))
                        .lineSpacing(3)

                    ForEach(item.paperIds.prefix(2), id: \.self) { pid in
                        if let target = store.paper(by: pid) {
                            NavigationLink(value: target) {
                                HStack {
                                    Text(target.koreanTitle)
                                        .font(.caption.weight(.bold))
                                        .foregroundStyle(palette.ink)
                                        .lineLimit(1)
                                    Spacer()
                                    Image(systemName: "arrow.up.right")
                                        .font(.caption2)
                                        .foregroundStyle(palette.muted)
                                }
                                .padding(9)
                                .background(palette.elevated)
                                .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
                .padding(14)
                .editorialCard(palette)
            }
        }
    }

    // MARK: - 4. Editorial Deep Dossier

    private var dossierView: some View {
        let activeDossier = store.dossiers.indices.contains(selectedDossierIndex)
            ? store.dossiers[selectedDossierIndex]
            : store.dossiers.first

        return VStack(alignment: .leading, spacing: 14) {
            if store.dossiers.count > 1 {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) {
                        ForEach(Array(store.dossiers.enumerated()), id: \.offset) { idx, d in
                            Button {
                                DeskHaptics.soft()
                                selectedDossierIndex = idx
                            } label: {
                                Text("#\(String(format: "%02d", d.issueNo)) \(d.topic)")
                                    .font(.system(size: 11.5, weight: .bold))
                                    .padding(.horizontal, 11)
                                    .padding(.vertical, 6)
                                    .background(selectedDossierIndex == idx ? palette.ink : palette.card)
                                    .foregroundStyle(selectedDossierIndex == idx ? palette.paper : palette.ink)
                                    .clipShape(Capsule())
                                    .overlay(Capsule().stroke(palette.border, lineWidth: 1))
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
            }

            if let dossier = activeDossier {
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        Text("DEEP DOSSIER #\(String(format: "%02d", dossier.issueNo)) · \(dossier.topic)")
                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                            .padding(.horizontal, 10)
                            .padding(.vertical, 5)
                            .background(palette.yellow)
                            .foregroundStyle(palette.onAccent)
                            .clipShape(Capsule())
                        Spacer()
                        Text("격주 발행")
                            .font(.system(.caption2, design: .monospaced))
                            .foregroundStyle(palette.muted)
                    }

                    Text(dossier.title)
                        .font(.title3.weight(.heavy))
                        .foregroundStyle(palette.ink)

                    if !dossier.subtitle.isEmpty {
                        Text(dossier.subtitle)
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(palette.indigo)
                    }

                    Text(dossier.executiveSummary)
                        .font(.subheadline)
                        .foregroundStyle(palette.ink.opacity(0.9))
                        .lineSpacing(4)
                        .padding(12)
                        .background(palette.elevated)
                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))

                    ForEach(Array(dossier.threeShifts.enumerated()), id: \.offset) { idx, shift in
                        VStack(alignment: .leading, spacing: 6) {
                            Text("SHIFT 0\(idx + 1)")
                                .font(.system(.caption2, design: .monospaced).weight(.bold))
                                .foregroundStyle(palette.indigo)
                            Text(shift.title)
                                .font(.subheadline.weight(.heavy))
                                .foregroundStyle(palette.ink)
                            Text(shift.detail)
                                .font(.caption)
                                .foregroundStyle(palette.muted)
                                .lineSpacing(3)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(12)
                        .background(palette.elevated)
                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    }

                    if !dossier.adoptionChecklist.isEmpty {
                        VStack(alignment: .leading, spacing: 6) {
                            Text("실무 도입 체크리스트")
                                .font(.caption.weight(.heavy))
                                .foregroundStyle(palette.coral)
                            ForEach(Array(dossier.adoptionChecklist.enumerated()), id: \.offset) { idx, point in
                                Text("0\(idx + 1). \(point)")
                                    .font(.caption)
                                    .foregroundStyle(palette.ink)
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(12)
                        .background(palette.elevated)
                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    }

                    if !dossier.readingCourse.isEmpty {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("4단계 필독 코스")
                                .font(.caption.weight(.heavy))
                                .foregroundStyle(palette.indigo)
                            ForEach(dossier.readingCourse) { step in
                                if let target = store.paper(by: step.paperId) {
                                    NavigationLink(value: target) {
                                        VStack(alignment: .leading, spacing: 3) {
                                            Text(step.stepLabel)
                                                .font(.system(.caption2, design: .monospaced).weight(.bold))
                                                .foregroundStyle(palette.indigo)
                                            Text(target.koreanTitle)
                                                .font(.subheadline.weight(.bold))
                                                .foregroundStyle(palette.ink)
                                                .multilineTextAlignment(.leading)
                                            Text(step.note)
                                                .font(.caption)
                                                .foregroundStyle(palette.muted)
                                        }
                                        .frame(maxWidth: .infinity, alignment: .leading)
                                        .padding(11)
                                        .background(palette.elevated)
                                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                                    }
                                    .buttonStyle(.plain)
                                }
                            }
                        }
                    }
                }
                .padding(16)
                .editorialCard(palette)
            } else {
                Text("에디토리얼 특집 리포트를 불러오는 중입니다.")
                    .font(.subheadline)
                    .foregroundStyle(palette.muted)
                    .frame(maxWidth: .infinity)
                    .padding(28)
                    .editorialCard(palette)
            }
        }
    }

    private func labFilterChip(title: String, count: Int, active: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text("\(title) \(count)")
                .font(.system(size: 11.5, weight: .bold))
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background(active ? palette.ink : palette.card)
                .foregroundStyle(active ? palette.paper : palette.ink)
                .clipShape(Capsule())
                .overlay(Capsule().stroke(palette.border, lineWidth: 1))
        }
        .buttonStyle(.plain)
    }
}
