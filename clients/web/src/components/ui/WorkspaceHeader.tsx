import type { ReactNode } from "react";
import { PageIntro } from "./PageIntro";
import { WorkspaceTabs, type WorkspaceTabItem } from "./WorkspaceTabs";

interface WorkspaceHeaderProps<T extends string> {
  title: ReactNode;
  taskLabel: ReactNode;
  idPrefix: string;
  tabs: readonly WorkspaceTabItem<T>[];
  activeId: T;
  panelId: string;
  tabLabel: string;
  tabsClassName?: string;
  /** The task's purpose line under the header (design basis H.1); `useModeHeader().purpose`. */
  purpose?: string;
  /** Optional level-2 view switcher placed inline beside the purpose line to save vertical space. */
  subnav?: ReactNode;
  /**
   * Heading level for the workspace title.
   *
   * A page has exactly one top-level heading, and `workspacePatterns.ts` is the one place that
   * decides who owns it: a `consolidated` page's workspace renders it (level 1), while a
   * `local-tabs` page's heading belongs to the shell and the workspace's own header is a section
   * under it (level 2). Without that distinction the three surfaces Wave 9 gave a header of their
   * own - strategy, research and agents - rendered a second top-level heading beside the shell's,
   * which the whole-product browser sweep reports as a document-structure defect (and which no
   * source-text test could see). `workspaceHeaderTitleLevel(page)` computes the level from the
   * registry.
   */
  titleLevel?: 1 | 2;
  onActivate: (id: T) => void;
  /**
   * A parked screen (no tab of its own, web client design): the way back to its area, drawn
   * on its own line above the title row, in place of the tab row.
   */
  back?: { label: string; onBack: () => void } | null;
  /** The purpose on the title's line (the design's page head: "Opportunities  Everything …"). */
  inlinePurpose?: boolean;
  /**
   * "Read-only for your role", said once at the top of the page for a role the server lets read
   * but not write here (review round 3, B12); null for a role that writes.
   */
  readOnlyNote?: string | null;
}

export function WorkspaceHeader<T extends string>({
  title,
  taskLabel,
  idPrefix,
  tabs,
  activeId,
  panelId,
  tabLabel,
  tabsClassName,
  purpose = "",
  subnav,
  titleLevel = 1,
  onActivate,
  back = null,
  inlinePurpose = false,
  readOnlyNote = null,
}: WorkspaceHeaderProps<T>) {
  // One tab is no choice: an area with a single screen shows no tab row (at most two levels).
  const showTabs = !back && tabs.length > 1;
  // The tab row holds tabs only (UX_REFERENCE rule 26): a page's actions live in the page,
  // beside what they act on, so every page's tab bar looks the same.
  if (titleLevel === 2) {
    // Under the shell's page title (local-tabs pages) a second visible title repeats it
    // ("Research Data" twice, #30): keep the heading for assistive technology only and let
    // the task tabs and the primary action form one row.
    return (
      <header className="workspace-page-header workspace-subheader">
        <h2 className="visually-hidden">{title}</h2>
        {showTabs && <WorkspaceTabs
          idPrefix={idPrefix}
          label={tabLabel}
          tabs={tabs}
          activeId={activeId}
          panelId={panelId}
          className={tabsClassName}
          onActivate={onActivate}
        />}
      </header>
    );
  }

  const heading =
    titleLevel === 1 ? (
      <h1>{title}</h1>
    ) : (
      <h2>{title}</h2>
    );

  return (
    <>
    {/* A parked screen's way back to its area sits on its own line above the title row: the
        title row holds the title and tabs only (UX_REFERENCE rule 26), and a parked screen has
        no tabs, so the crumb is the page's navigation, not an action in its header. */}
    {back ? (
      <div className="nx-back-row" data-back-row="">
        <button type="button" className="nx-back" onClick={back.onBack} data-back-to={back.label}>
          <span aria-hidden="true">←</span> {back.label}
        </button>
      </div>
    ) : null}
    <header className={inlinePurpose ? "workspace-page-header nx-page-head" : "workspace-page-header"}>
      {/* One 40 px row (UX-04): the title on the left, the task tabs and the primary action on
          the right. The active task is the selected tab, so the eyebrow that repeated it is read
          by screen readers only. */}
      <div className="workspace-page-heading">
        <span className="eyebrow visually-hidden">{taskLabel}</span>
        {heading}
        {/* The page contract's purpose line (design basis H.1), on the title's line: drawn by
            PageIntro like every other page's, so it carries `data-purpose`. */}
        {inlinePurpose ? <PageIntro purpose={purpose} id={activeId} className="nx-page-purpose" /> : null}
        {readOnlyNote ? <span className="nx-read-only" data-read-only-role="">{readOnlyNote}</span> : null}
      </div>
      {showTabs ? (
        <div className="workspace-page-header-actions">
          <WorkspaceTabs
            idPrefix={idPrefix}
            label={tabLabel}
            tabs={tabs}
            activeId={activeId}
            panelId={panelId}
            className={tabsClassName}
            onActivate={onActivate}
          />
        </div>
      ) : null}
    </header>
    {inlinePurpose ? null : subnav ? (
      <div className="workspace-page-intro-row">
        <PageIntro purpose={purpose} id={activeId} />
        <div className="workspace-page-subnav">{subnav}</div>
      </div>
    ) : (
      <PageIntro purpose={purpose} id={activeId} />
    )}
    </>
  );
}
