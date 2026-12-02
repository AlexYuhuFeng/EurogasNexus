import { personFunction } from "@/app/experience/roleComposition";
import { localDeadlineToUtc } from "@/app/model/decisionDeadline";
import { sourceSystemLabel } from "@/app/model/enumLabels";
import { tabLabels } from "@/components/ui/tabLabels";
import { useEffect, useMemo, useState } from "react";
import { displayTime } from "@/app/time/displayTime";
import { useTranslation } from "react-i18next";
import { auditActionLabel, auditActorLabel, auditOutcomeLabel, auditResourceLabel } from "@/app/model/auditPresentation";
import {
  api,
  type AccessApiKeyDTO,
  type AccessUserDTO,
  type AccountOptionsDTO,
  type SetupViewDTO,
  type AuditEventDTO,
  type CurrentUserDTO,
} from "@/api/client";
import {
  apiKeyReadiness,
  apiKeyRequest,
  declaredScopes,
  roleRows,
  scopeFamilyRows,
  undeclaredScopes,
  type DataScopeCatalogue,
} from "@/app/model/accessCatalogueModel";
import { Button, PanelHeader, PeriodPicker, StatusBadge, WorkspaceTabs } from "@/components/ui";
import { LicenceRegisterPanel } from "@/components/LicenceRegisterPanel";
import { AccessUsers } from "@/components/AccessUsers";
import { OPEN_SETUP_EVENT } from "@/components/FirstRunSetup";
import { groupPermissions } from "@/app/permissionVocabulary";
import { useUrlView } from "@/app/navigation/useUrlView";
import { PanelHelp } from "@/components/ui/PanelHelp";

type AccessViewId = "users" | "api_keys" | "catalogue" | "audit" | "sso" | "setup";
const ACCESS_VIEWS: AccessViewId[] = ["users", "api_keys", "catalogue", "audit", "sso", "setup"];

interface AccessCenterProps {
  currentUser: CurrentUserDTO | null;
  t: (key: string) => string;
}

/** An audit or key instant in the app's time format and zone, never the browser's locale. */
function formatTime(value: string | null | undefined): string {
  return displayTime(value);
}

export function AccessCenter({ currentUser, t }: AccessCenterProps) {
  const [activeView, setActiveView] = useUrlView<AccessViewId>("access", "users");
  const [users, setUsers] = useState<AccessUserDTO[]>([]);
  const [usersLoaded, setUsersLoaded] = useState(false);
  const { i18n } = useTranslation();
  const language = i18n.language ?? "en";
  // The audit trail names people, not principal ids.
  const principalNames = useMemo(
    () => new Map(users.map((user) => [user.principal_id, user.display_name || user.name])),
    [users],
  );
  const [accountOptions, setAccountOptions] = useState<AccountOptionsDTO | null>(null);
  const [keys, setKeys] = useState<AccessApiKeyDTO[]>([]);
  const [audit, setAudit] = useState<AuditEventDTO[]>([]);
  // Investigation walk (#59): an explicit window and filter, and a continuation that pages
  // past any page size without repeating or skipping an event.
  const [auditFrom, setAuditFrom] = useState("");
  const [auditTo, setAuditTo] = useState("");
  const [auditAction, setAuditAction] = useState("");
  const [auditCursor, setAuditCursor] = useState<string | null>(null);
  const [auditBusy, setAuditBusy] = useState(false);
  const auditParams = () => ({
    limit: "100",
    action: auditAction.trim(),
    start_utc: localDeadlineToUtc(auditFrom) ?? "",
    end_utc: localDeadlineToUtc(auditTo) ?? "",
  });
  const searchAudit = async () => {
    setAuditBusy(true);
    try {
      const response = await api.auditEvents(auditParams());
      setAudit(response.data);
      setAuditCursor(response.meta.continuation?.cursor ?? null);
    } catch {
      setError("access.load_failed");
    } finally {
      setAuditBusy(false);
    }
  };
  const moreAudit = async () => {
    if (!auditCursor) return;
    setAuditBusy(true);
    try {
      const response = await api.auditEvents({ ...auditParams(), cursor: auditCursor });
      setAudit((current) => [...current, ...response.data]);
      setAuditCursor(response.meta.continuation?.cursor ?? null);
    } catch {
      setError("access.load_failed");
    } finally {
      setAuditBusy(false);
    }
  };
  const [sso, setSso] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  // The two published catalogues. They are the deployment's own declaration of what a role grants
  // and which scope families exist, so the surface can stop editing grants against a vocabulary it
  // cannot see - and off them, the API-key form offers scopes that are declared rather than typed.
  const [roles, setRoles] = useState<Record<string, string[]> | null>(null);
  const [scopeCatalogue, setScopeCatalogue] = useState<DataScopeCatalogue | null>(null);
  // The create-key draft.
  const [keyPrincipalId, setKeyPrincipalId] = useState("");
  const [keyDisplayName, setKeyDisplayName] = useState("");
  const [keyExpiresOn, setKeyExpiresOn] = useState("");
  const [keyScopes, setKeyScopes] = useState<string[]>([]);
  // The bearer the route returned, held only long enough to show it once. It is never stored, never
  // re-read and cleared as soon as the operator leaves the view.
  const [issuedKey, setIssuedKey] = useState<string | null>(null);
  const [keyBusy, setKeyBusy] = useState(false);
  const [busyRows, setBusyRows] = useState<Record<string, boolean>>({});
  const [rowErrors, setRowErrors] = useState<Record<string, string | null>>({});

  useEffect(() => { if (activeView !== "api_keys") setIssuedKey(null); }, [activeView]);

  async function mutateRow(id: string, action: () => Promise<void>) {
    if (busyRows[id]) return;
    setBusyRows((current) => ({ ...current, [id]: true }));
    setRowErrors((current) => ({ ...current, [id]: null }));
    try { await action(); }
    catch { setRowErrors((current) => ({ ...current, [id]: "access.mutation_failed" })); }
    finally { setBusyRows((current) => ({ ...current, [id]: false })); }
  }

  const isAdmin = Boolean(currentUser?.permissions.includes("identity.manage"));
  const canReadAudit = Boolean(currentUser?.permissions.includes("audit.read"));
  const visibleViews: AccessViewId[] = isAdmin ? ACCESS_VIEWS : canReadAudit ? ["audit"] : [];
  const effectiveView: AccessViewId = visibleViews.includes(activeView)
    ? activeView
    : (visibleViews[0] ?? "audit");

  const draft = {
    principalId: keyPrincipalId,
    displayName: keyDisplayName,
    expiresOn: keyExpiresOn,
    scopes: keyScopes,
  };
  const readiness = apiKeyReadiness({ draft, catalogue: scopeCatalogue });
  const undeclared = undeclaredScopes(keyScopes, scopeCatalogue);
  const availableScopes = declaredScopes(scopeCatalogue);

  useEffect(() => {
    if (!isAdmin && !canReadAudit) {
      setError("access.requires_admin");
      return;
    }
    setError(null);
    if (!isAdmin) {
      api.auditEvents({ limit: "100" })
        .then((response) => {
          setAudit(response.data);
          setAuditCursor(response.meta.continuation?.cursor ?? null);
        })
        .catch(() => setError("access.load_failed"));
      return;
    }
    Promise.all([
      api.accessUsers().then((response) => {
        setUsers(response.data);
        setAccountOptions(response.meta.account_options ?? null);
        setUsersLoaded(true);
      }),
      api.accessApiKeys().then((response) => setKeys(response.data)),
      api.auditEvents({ limit: "100" }).then((response) => {
        setAudit(response.data);
        setAuditCursor(response.meta.continuation?.cursor ?? null);
      }),
      api.ssoProfile().then((response) => setSso(response.data)),
      api.accessRoles().then((response) => setRoles(response.data)),
      api.accessDataScopes().then((response) => setScopeCatalogue(response.data)),
    ]).catch(() => {
      setError("access.load_failed");
      // A failed read ends the loading rows: the error line explains, the grid shows none.
      setUsersLoaded(true);
    });
  }, [isAdmin, canReadAudit]);

  async function createKey() {
    const body = apiKeyRequest({ draft, catalogue: scopeCatalogue }, readiness);
    if (!body) return;
    setKeyBusy(true);
    setError(null);
    try {
      const response = await api.createAccessApiKey(body);
      // The route returns the bearer exactly once; the surface shows it and keeps only the record.
      setIssuedKey(response.data.api_key);
      const refreshed = await api.accessApiKeys();
      setKeys(refreshed.data);
      setKeyDisplayName("");
      setKeyScopes([]);
      setKeyExpiresOn("");
    } catch {
      setError("access.key.create_failed");
    } finally {
      setKeyBusy(false);
    }
  }

  async function revokeKey(keyId: string) {
    await mutateRow(keyId, async () => {
      await api.revokeAccessApiKey(keyId);
      const response = await api.accessApiKeys();
      setKeys(response.data);
    });
  }

  if (!isAdmin && !canReadAudit) {
    return (
      <div className="workspace-grid access-page">
        <div className="workspace-panel span-3">
          <PanelHeader title={t("access.title")} />
          <p className="panel-copy">{t("access.restricted")}</p>
        </div>
      </div>
    );
  }

  return (
    <div className={`workspace-grid access-page access-view-${effectiveView}`}>
      {/* The page header names the page; this line adds only who is signed in (#69). */}
      <div className="span-3 access-admin-strip access-admin-line">
        <PanelHelp text={t("access.subtitle")} label={t("panel.how_to_read")} />
        {currentUser && <span className="muted">{`${currentUser.display_name ?? currentUser.name}${personFunction(currentUser) ? ` · ${t(`person.function.${personFunction(currentUser)}`)}` : ""}`}</span>}
      </div>
      <WorkspaceTabs
        idPrefix="access-tab"
        label={t("access.workspace_views")}
        tabs={visibleViews.map((view) => ({
          id: view,
          ...tabLabels(t, `access.view.${view}`),
          controls: "access-active-panel",
        }))}
        activeId={effectiveView}
        panelId="access-active-panel"
        className="access-view-tabs span-3"
        onActivate={(view) => setActiveView(view as AccessViewId)}
      />

      {error && <div className="workspace-panel span-3"><p className="panel-copy">{t(error)}</p></div>}

      {isAdmin && effectiveView === "users" && (
        <div id="access-active-panel" role="tabpanel" aria-labelledby="access-tab-users" className="workspace-panel span-3">
          <AccessUsers
            users={users}
            accountOptions={accountOptions}
            roles={roles}
            scopeCatalogue={scopeCatalogue}
            currentUser={currentUser}
            loaded={usersLoaded}
            t={t}
            onUsersChange={setUsers}
          />
        </div>
      )}

      {isAdmin && effectiveView === "api_keys" && (() => {
        const familyGroups = scopeFamilyRows(scopeCatalogue).filter((group) => group.scopes.length > 0);
        const scopeGroups = familyGroups.length > 0
          ? familyGroups
          : availableScopes.length > 0
            ? [{ family: null as string | null, scopes: availableScopes }]
            : [];
        const renderScopeOption = (scope: string) => (
          <label key={scope} className="access-key-scope">
            <input
              type="checkbox"
              checked={keyScopes.includes(scope)}
              onChange={(event) =>
                setKeyScopes((current) =>
                  event.target.checked
                    ? [...current, scope]
                    : current.filter((item) => item !== scope),
                )
              }
            />
            <span title={scope}>{scope === "*" ? t("access.grant.wildcard") : sourceSystemLabel(scope)}</span>
          </label>
        );
        return (
          <div id="access-active-panel" role="tabpanel" aria-labelledby="access-tab-api_keys" className="workspace-panel span-3">
            {/* Issuing a key had no surface: the panel could revoke one but not create one, so the
                most common administration act needed the API. The rule mirrors the route (principal,
                a 1..128 character name, declared scopes) and the bearer is shown once, because that
                is what the route promises - it is never stored and never re-read. */}
            <section className="access-key-create" aria-label={t("access.key.create")}>
              <h3>{t("access.key.create")}</h3>
              <PanelHelp text={t("access.key.create_note")} label={t("panel.how_to_read")} />
              <div className="access-key-form">
                <label>
                  {t("access.key.owner")}
                  <select
                    value={keyPrincipalId}
                    onChange={(event) => setKeyPrincipalId(event.target.value)}
                  >
                    <option value="">{t("access.key.choose_principal")}</option>
                    {/* A key acts as its owner, so an administrator issues keys for service
                        principals and themself only; people create their own in Settings. */}
                    {users.filter((user) => user.principal_type !== "USER" || user.principal_id === currentUser?.principal_id).map((user) => (
                      <option key={user.principal_id} value={user.principal_id}>
                        {user.display_name} · {user.principal_id}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("access.key_label")}
                  <input
                    value={keyDisplayName}
                    maxLength={128}
                    onChange={(event) => setKeyDisplayName(event.target.value)}
                  />
                </label>
                <label>
                  {t("access.key.expires_on")}
                  <PeriodPicker label={t("access.key.expires_on")} value={keyExpiresOn} clearable onChange={setKeyExpiresOn} />
                </label>
              </div>
              <fieldset className="access-key-scopes">
                <legend>{t("access.key.scopes")}</legend>
                {availableScopes.length === 0 ? (
                  <span className="muted">{t("access.catalogue.unavailable")}</span>
                ) : (
                  <>
                    <div className="access-key-scope-toolbar">
                      <span className="access-key-scope-count">
                        {keyScopes.length > 0
                          ? t("access.grant.selected").replace("{{count}}", String(keyScopes.length))
                          : t("access.grant.none")}
                      </span>
                      {keyScopes.length > 0 && (
                        <Button variant="quiet" size="sm" onClick={() => setKeyScopes([])}>
                          {t("period.clear")}
                        </Button>
                      )}
                    </div>
                    {scopeGroups.map((group) => (
                      <div key={group.family ?? "all"} className="access-key-scope-group">
                        {group.family && (
                          <p className="access-key-scope-group-title">{t(`access.catalogue.family_${group.family}`)}</p>
                        )}
                        <div className="access-key-scope-grid">
                          {group.scopes.map(renderScopeOption)}
                        </div>
                      </div>
                    ))}
                  </>
                )}
              </fieldset>
              {readiness.blockerKeys.length > 0 && (
                <ul className="access-key-blockers">
                  {readiness.blockerKeys.map((key) => (
                    <li key={key}>{t(key)}</li>
                  ))}
                </ul>
              )}
              {undeclared.length > 0 && (
                <p className="strategy-error">
                  {t("access.key.undeclared")}: {undeclared.join(", ")}
                </p>
              )}
              <div className="access-key-actions">
                <Button
                  variant="primary"
                  size="md"
                  loading={keyBusy}
                  disabled={!readiness.canCreate || keyBusy}
                  onClick={() => void createKey()}
                >
                  {t("access.key.issue")}
                </Button>
              </div>
              {issuedKey && (
                <div className="access-key-issued" role="status">
                  <p className="panel-copy">{t("access.key.issued_once")}</p>
                  <code className="access-key-secret">{issuedKey}</code>
                  <Button variant="secondary" size="sm" onClick={() => setIssuedKey(null)}>
                    {t("access.key.dismiss")}
                  </Button>
                </div>
              )}
            </section>
            <div className="data-table" tabIndex={0}>
              <div className="data-table-row header five">
                <span>{t("access.key_label")}</span>
                <span>{t("access.key_owner")}</span>
                <span>{t("access.key_prefix")}</span>
                <span>{t("access.key_status")}</span>
                <span>{t("access.actions")}</span>
              </div>
              {keys.map((key) => (
                <div key={`access-key-${key.key_id}`} className="data-table-row five">
                  <strong>{key.display_name}</strong>
                  <span>{key.principal_id}</span>
                  <span>{key.key_prefix}***</span>
                  <StatusBadge variant="source" status={key.revoked_at_utc ? "revoked" : "active"}>{key.revoked_at_utc ? t("access.revoked") : t("access.active")}</StatusBadge>
                  <Button
                    variant="danger"
                    size="sm"
                    loading={Boolean(busyRows[key.key_id])}
                    disabled={Boolean(key.revoked_at_utc) || Boolean(busyRows[key.key_id])}
                    onClick={() => void revokeKey(key.key_id)}
                  >
                    {t("access.revoke")}
                  </Button>
                  {rowErrors[key.key_id] && <span role="alert">{t(rowErrors[key.key_id]!)}</span>}
                </div>
              ))}
            </div>
          </div>
        );
      })()}

      {isAdmin && effectiveView === "catalogue" && (
        <div id="access-active-panel" role="tabpanel" aria-labelledby="access-tab-catalogue" className="workspace-panel span-3">
          {/* What the platform declares, read from the routes that publish it: the roles and the
              permissions they grant, and the data-scope families an entitlement may name. Without
              these the users view edited grants against a vocabulary the administrator could not
              see, and a scope typo looked like any other value. */}
          <section className="access-catalogue" aria-label={t("access.view.catalogue")}>
            <h3>{t("access.catalogue.roles")}</h3>
            {roleRows(roles).length === 0 ? (
              <p className="muted">{t("access.catalogue.unavailable")}</p>
            ) : (
              <div className="data-table" tabIndex={0}>
                <div className="data-table-row header two">
                  <span>{t("access.roles")}</span>
                  <span>{t("access.catalogue.permissions")}</span>
                </div>
                {roleRows(roles).map((row) => (
                  <div key={row.role} className="data-table-row two access-role-row">
                    <strong>{row.role}</strong>
                    {row.permissions.length > 0 ? (
                      <div className="access-role-grants">
                        {/* By business area, in plain words; the exact keys on request (#25). */}
                        <dl>
                          {groupPermissions(row.permissions).map((group) => (
                            <div key={group.area}>
                              <dt>{t(`access.permission.area.${group.area}`)}</dt>
                              <dd>
                                {group.actions.map((action) => (action.actionKey ? t(action.actionKey) : action.key)).join(" · ")}
                              </dd>
                            </div>
                          ))}
                        </dl>
                        <details className="access-technical-keys">
                          <summary>{t("access.permission.technical_keys")}</summary>
                          <code>{row.permissions.join(", ")}</code>
                        </details>
                      </div>
                    ) : (
                      <span>{t("access.catalogue.grants_nothing")}</span>
                    )}
                  </div>
                ))}
              </div>
            )}
            <h3>{t("access.catalogue.scope_families")}</h3>
            {scopeFamilyRows(scopeCatalogue).length === 0 ? (
              <p className="muted">{t("access.catalogue.unavailable")}</p>
            ) : (
              <div className="data-table" tabIndex={0}>
                <div className="data-table-row header two">
                  <span>{t("access.catalogue.family")}</span>
                  <span>{t("access.key.scopes")}</span>
                </div>
                {scopeFamilyRows(scopeCatalogue).map((row) => (
                  <div key={row.family} className="data-table-row two">
                    <strong>{t(`access.catalogue.family_${row.family}`)}</strong>
                    <span title={row.scopes.join(", ")}>{row.scopes.map((scope) => sourceSystemLabel(scope)).join(", ")}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
          <LicenceRegisterPanel t={t} />
        </div>
      )}

      {effectiveView === "audit" && (
        <div id="access-active-panel" role="tabpanel" aria-labelledby="access-tab-audit" className="workspace-panel span-3">
          <form
            className="access-audit-filters"
            onSubmit={(event) => {
              event.preventDefault();
              void searchAudit();
            }}
          >
            <label>
              <span>{t("access.audit_from")}</span>
              <PeriodPicker kind="datetime" label={t("access.audit_from")} value={auditFrom} clearable onChange={setAuditFrom} />
            </label>
            <label>
              <span>{t("access.audit_to")}</span>
              <PeriodPicker kind="datetime" label={t("access.audit_to")} value={auditTo} clearable onChange={setAuditTo} />
            </label>
            <label>
              <span>{t("access.audit_action")}</span>
              <input value={auditAction} maxLength={64} onChange={(event) => setAuditAction(event.target.value)} />
            </label>
            <button type="submit" disabled={auditBusy}>{t("access.audit_search")}</button>
          </form>
          <div className="data-table" tabIndex={0}>
            {/* The server's detail (`reason=invalid_credentials`) is evidence for a log search: it
                stays in the row's title, not in a column of codes. */}
            <div className="data-table-row header five">
              <span>{t("access.audit_time")}</span>
              <span>{t("access.audit_actor")}</span>
              <span>{t("access.audit_action")}</span>
              <span>{t("access.audit_resource")}</span>
              <span>{t("access.audit_outcome")}</span>
            </div>
            {audit.map((event) => (
              <div key={`audit-${event.event_id}`} className="data-table-row five" title={event.detail || undefined}>
                <span>{formatTime(event.event_ts_utc)}</span>
                <strong title={event.principal}>{auditActorLabel(event.principal, principalNames)}</strong>
                <span title={event.action}>{auditActionLabel(event.action, t, language)}</span>
                <span title={event.resource}>{auditResourceLabel(event.resource, t, language, principalNames)}</span>
                <span title={event.outcome}>{auditOutcomeLabel(event.outcome, t, language)}</span>
              </div>
            ))}
          </div>
          <p className="access-audit-continuation">
            <span className="muted">{t("access.audit_shown").replace("{{count}}", String(audit.length))}</span>
            {auditCursor && (
              <button type="button" className="secondary-button" disabled={auditBusy} onClick={() => void moreAudit()}>
                {t("access.audit_more")}
              </button>
            )}
          </p>
        </div>
      )}

      {isAdmin && effectiveView === "setup" && (
        <div id="access-active-panel" role="tabpanel" aria-labelledby="access-tab-setup" className="workspace-panel span-3">
          <SetupPanel t={t} />
        </div>
      )}

      {isAdmin && effectiveView === "sso" && (
        <div id="access-active-panel" role="tabpanel" aria-labelledby="access-tab-sso" className="workspace-panel span-3">
          <PanelHeader title={t("access.sso_title")} />
          <SsoProfile sso={sso} t={t} />
        </div>
      )}
    </div>
  );
}


/** Admin → Access → Setup: where the first-run guide stands, and the way back into it. */
function SetupPanel({ t }: { t: (key: string) => string }) {
  const [state, setState] = useState<SetupViewDTO["state"] | null>(null);
  useEffect(() => {
    api.setup().then((response) => setState(response.data.state)).catch(() => setState(null));
  }, []);
  return (
    <section className="access-setup" aria-labelledby="access-setup-title">
      <PanelHeader headingId="access-setup-title" title={t("access.setup.title")} />
      <p className="panel-copy">{t("access.setup.body")}</p>
      {state && (
        <p className="panel-copy" data-setup-status={state.status}>
          <StatusBadge tone={state.status === "completed" ? "ok" : "neutral"}>{t(`access.setup.status.${state.status}`)}</StatusBadge>
          {state.configured_by ? ` ${t(`access.setup.by.${state.configured_by}`)}` : ""}
        </p>
      )}
      <Button variant="primary" size="md" onClick={() => window.dispatchEvent(new Event(OPEN_SETUP_EVENT))}>
        {t("access.setup.open")}
      </Button>
    </section>
  );
}

/** The SSO settings as labelled rows (they are set in the deployment, so read-only here). */
const SSO_FIELDS = ["issuer", "client_id", "audience", "redirect_uri", "provisioning_mode", "role_claim", "scope_claim", "client_secret_configured", "groups_role_map", "groups_scope_map"] as const;

function ssoValue(value: unknown, t: AccessCenterProps["t"]): string {
  if (value === true) return t("access.sso.yes");
  if (value === false) return t("access.sso.no");
  if (value === null || value === undefined || value === "") return t("access.sso.not_set");
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    return entries.length === 0 ? t("access.sso.none") : entries.map(([key, mapped]) => `${key} → ${String(mapped)}`).join(" · ");
  }
  const text = String(value);
  const key = `access.sso.value.${text}`;
  const label = t(key);
  return label === key ? text : label;
}

function SsoProfile({ sso, t }: { sso: Record<string, unknown> | null; t: AccessCenterProps["t"] }) {
  if (!sso) return <p className="panel-copy muted">{t("access.sso.loading")}</p>;
  const configured = typeof sso.issuer === "string" && sso.issuer.trim() !== "";
  return (
    <>
      <p className="panel-copy">{t(configured ? "access.sso.configured" : "access.sso.not_configured")}</p>
      <div className="kv-list access-sso-list">
        {SSO_FIELDS.map((field) => (
          <div key={field} data-sso-field={field}>
            <span>{t(`access.sso.field.${field}`)}</span>
            <strong>{ssoValue(sso[field], t)}</strong>
          </div>
        ))}
      </div>
    </>
  );
}
