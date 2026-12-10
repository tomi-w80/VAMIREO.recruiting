import { useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import { Icon, type IconName } from "./Icon";
import { SYS_NAV, WORK_NAV, isActive, isGroup, visibleEntries, type NavEntry, type NavGroup } from "./nav";

const OPEN_KEY = "vr-nav-open";

function loadOpen(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(OPEN_KEY) ?? "[]") as string[]);
  } catch {
    return new Set();
  }
}

function Group({
  group,
  path,
  open,
  onToggle,
}: {
  group: NavGroup;
  path: string;
  open: boolean;
  onToggle: () => void;
}) {
  const id = `nav-gruppe-${group.id}`;
  const containsActive = group.items.some((i) => isActive(i, path));
  return (
    <li>
      <button
        className={`nav-entry nav-group${containsActive ? " contains-active" : ""}`}
        aria-expanded={open}
        aria-controls={id}
        onClick={onToggle}
      >
        <Icon name={group.icon} />
        <span className="nav-label">{group.label}</span>
        <Icon name={open ? "chevronDown" : "chevronRight"} size={18} className="chevron" />
      </button>
      <ul id={id} className="nav-sub" hidden={!open}>
        {group.items.map((i) => (
          <li key={i.to}>
            <Link
              to={i.to}
              className={`nav-entry${isActive(i, path) ? " active" : ""}`}
              aria-current={isActive(i, path) ? "page" : undefined}
            >
              {i.label}
            </Link>
          </li>
        ))}
      </ul>
    </li>
  );
}

function AppTab({
  to,
  href,
  icon,
  label,
  active,
}: {
  to?: string;
  href?: string;
  icon: IconName;
  label: string;
  active?: boolean;
}) {
  const content = (
    <>
      <Icon name={icon} size={22} />
      <span>{label}</span>
    </>
  );
  return (
    <li>
      {href ? (
        <a className="app-tab" href={href}>
          {content}
        </a>
      ) : (
        <Link
          className={`app-tab${active ? " active" : ""}`}
          to={to!}
          aria-current={active ? "true" : undefined}
        >
          {content}
        </Link>
      )}
    </li>
  );
}

export function Sidebar({ open }: { open: boolean }) {
  const { me, can, branding } = useAuth();
  const { pathname, search } = useLocation();
  const full = pathname + search;
  const area = pathname.startsWith("/admin") ? "sys" : "recruiting";
  const work = visibleEntries(WORK_NAV, can);
  const sys = visibleEntries(SYS_NAV, can) as NavGroup[];
  const entries: NavEntry[] = area === "sys" ? sys : work;
  const [openGroups, setOpenGroups] = useState<Set<string>>(loadOpen);
  // Die Gruppe mit der aktuellen Seite ist aufgeklappt, außer sie wurde auf dieser Seite zugeklappt.
  const [activeClosedOn, setActiveClosedOn] = useState<string | null>(null);
  const activeGroupId =
    (entries.find((e) => isGroup(e) && e.items.some((i) => isActive(i, full))) as NavGroup | undefined)?.id ??
    null;
  const isOpen = (id: string) => (id === activeGroupId ? activeClosedOn !== pathname : openGroups.has(id));

  const toggle = (id: string) => {
    if (id === activeGroupId) {
      setActiveClosedOn(isOpen(id) ? pathname : null);
      return;
    }
    const next = new Set(openGroups);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setOpenGroups(next);
    localStorage.setItem(OPEN_KEY, JSON.stringify([...next]));
  };

  const links = me?.workspace?.app_links ?? [];
  const sysStart = sys[0]?.items[0]?.to;
  return (
    <aside className="sidebar" id="seitennavigation" data-open={open}>
      <nav aria-label="Anwendungen">
        <ul className="app-tabs">
          {links.map((l) => (
            <AppTab key={l.key} href={l.url} icon={l.key} label={l.label} />
          ))}
          <AppTab to="/" icon="recruiting" label="recruiting" active={area === "recruiting"} />
          {sysStart && (
            <>
              <li className="app-tabs-sep" aria-hidden="true" />
              <AppTab to={sysStart} icon="gear" label="sys" active={area === "sys"} />
            </>
          )}
        </ul>
      </nav>
      <div className="app-title">
        VAMIREO<span>.recruiting</span>
        {area === "sys" && <div className="app-subtitle">Systemverwaltung</div>}
      </div>
      <nav className="nav" aria-label={area === "sys" ? "Systemverwaltung" : "Hauptnavigation"}>
        <ul className="plain">
          {entries.map((e) =>
            isGroup(e) ? (
              <Group key={e.id} group={e} path={full} open={isOpen(e.id)} onToggle={() => toggle(e.id)} />
            ) : (
              <li key={e.to}>
                <NavLink to={e.to} end className="nav-entry">
                  <Icon name={e.icon} />
                  <span className="nav-label">{e.label}</span>
                </NavLink>
              </li>
            ),
          )}
        </ul>
      </nav>
      <div className="sidebar-foot">
        {branding?.product_name} {branding?.version}
      </div>
    </aside>
  );
}
