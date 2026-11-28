import { useState, type FormEvent } from "react";
import {
  evidence,
  type Enquiry,
  type Maker,
  type Market,
  type Work,
} from "./market";

type Props = { market: Market; save: (next: Market) => void };
function values(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  const data = new FormData(e.currentTarget);
  return (key: string) => String(data.get(key) ?? "").trim();
}
function WorkList({ works }: { works: Work[] }) {
  return (
    <div className="works">
      {works.map((w) => (
        <article key={w.id}>
          <small>{w.kind}</small>
          <h3>{w.title}</h3>
          <p>{w.description}</p>
        </article>
      ))}
    </div>
  );
}
function Message({ e, name }: { e: Enquiry; name: string }) {
  return (
    <article className="message">
      <small>
        {e.kind} · {e.reply ? "Replied" : "Sent"} ·{" "}
        {new Date(e.sentAt).toLocaleDateString()}
      </small>
      <h3>{name}</h3>
      <p>{e.idea}</p>
      {e.reference && <p>Reference · {e.reference}</p>}
      {e.reply && (
        <p>
          <b>Workshop reply</b>
          <br />
          {e.reply}
        </p>
      )}
    </article>
  );
}
export function Buyer({ market, save, route }: Props & { route: string }) {
  const [search, filter] = useState("");
  const [kind, setKind] = useState("All");
  const [idea, setIdea] = useState("");
  const [query, suggest] = useState("");
  if (route === "sent")
    return (
      <>
        <h1>My enquiries</h1>
        {!market.enquiries.length && (
          <p>
            No enquiries sent yet. <a href="#browse">Explore the catalogue</a>
          </p>
        )}
        {market.enquiries.map((e) => (
          <Message
            key={e.id}
            e={e}
            name={market.makers.find((m) => m.id === e.makerId)!.name}
          />
        ))}
      </>
    );
  const maker = market.makers.find((m) => route === "maker/" + m.id);
  if (maker)
    return (
      <>
        <a href="#browse">← Catalogue</a>
        <h1>{maker.name}</h1>
        <p>
          {maker.craft} · {maker.bio}
        </p>
        <h2>Products and past projects</h2>
        <WorkList works={maker.works} />
        <section>
          <h2>Contact this workshop</h2>
          <form
            onSubmit={(e) => {
              const f = values(e);
              if (!f("idea")) return;
              save({
                ...market,
                enquiries: [
                  {
                    id: crypto.randomUUID(),
                    makerId: maker.id,
                    kind: f("kind"),
                    idea: f("idea"),
                    reference: f("reference"),
                    sentAt: new Date().toISOString(),
                    reply: "",
                  },
                  ...market.enquiries,
                ],
              });
              location.hash = "sent";
            }}
          >
            <label>
              Your custom idea
              <textarea
                name="idea"
                required
                value={idea}
                onChange={(e) => setIdea(e.target.value)}
              />
            </label>
            <label>
              Reference work
              <select name="reference">
                <option value="">General enquiry</option>
                {maker.works.map((w) => (
                  <option key={w.id}>{w.title}</option>
                ))}
              </select>
            </label>
            <label>
              Request type
              <select name="kind">
                <option>Information</option>
                <option>Quotation</option>
              </select>
            </label>
            <button className="primary">Send enquiry to {maker.name}</button>
          </form>
        </section>
      </>
    );
  const results = market.makers.flatMap((m) =>
    m.works.filter((w) => evidence(query, w) > 0).map((w) => ({ m, w })),
  );
  const catalogue = market.makers
    .map((m) => ({
      ...m,
      works: m.works.filter(
        (w) =>
          (kind === "All" || kind === w.kind) &&
          [m.name, m.craft, m.bio, w.title, w.description]
            .join(" ")
            .toLowerCase()
            .includes(search.trim().toLowerCase()),
      ),
    }))
    .filter((m) => m.works.length);
  return (
    <>
      <h1>Local makers and their work</h1>
      <p>
        Explore Colombo workshops or describe something you would like made.
      </p>
      <section className="prompt">
        <h2>What do you have in mind?</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            suggest(idea.trim());
          }}
        >
          <label>
            Describe your requirement
            <textarea
              value={idea}
              onChange={(e) => setIdea(e.target.value)}
              placeholder="I want a painted wooden display for my café wall…"
              required
            />
          </label>
          <button className="primary">Explore possible makers</button>
        </form>
        {query && (
          <div aria-live="polite">
            <h3>Relevant work for “{query}”</h3>
            <p>Keyword suggestions from the sample portfolios.</p>
            {results.length ? (
              results.map(({ m, w }) => (
                <p key={w.id}>
                  <a href={"#maker/" + m.id}>{m.name}</a> · {w.title}
                </p>
              ))
            ) : (
              <p>Try a material or craft, or browse the workshops below.</p>
            )}
          </div>
        )}
      </section>
      <h2>Catalogue</h2>
      <div className="filters">
        <label>
          Search catalogue
          <input
            type="search"
            placeholder="Workshop, product or skill"
            value={search}
            onChange={(e) => filter(e.target.value)}
          />
        </label>
        <label>
          Show
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            {["All", "Product", "Project"].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
      </div>
      {catalogue.length === 0 && (
        <p>No matching work. Try a different search or type.</p>
      )}
      <div className="catalogue">
        {catalogue.map((m) => (
          <section key={m.id}>
            <small>{m.craft}</small>
            <h2>
              <a href={"#maker/" + m.id}>{m.name}</a>
            </h2>
            <p>{m.bio}</p>
            <ul>
              {m.works.map((w) => (
                <li key={w.id}>
                  {w.title} <small>· {w.kind}</small>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  );
}
export function Worker({ market, save, tab }: Props & { tab: string }) {
  const [id, select] = useState(market.makers[0].id);
  const maker = market.makers.find((m) => m.id === id)!;
  const update = (next: Maker) =>
    save({
      ...market,
      makers: market.makers.map((m) => (m.id === id ? next : m)),
    });
  const inbox = market.enquiries.filter((e) => e.makerId === id);
  return (
    <>
      <h1>Workshop workspace</h1>
      <label>
        Preview workshop
        <select value={id} onChange={(e) => select(e.target.value)}>
          {market.makers.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
      </label>
      <nav aria-label="Workshop sections">
        {["profile", "showcase", "inbox"].map((t) => (
          <a
            aria-current={tab === t ? "page" : undefined}
            key={t}
            href={"#worker/" + t}
          >
            {t === "profile"
              ? "Profile"
              : t === "inbox"
                ? "Client requests"
                : "Products and projects"}
          </a>
        ))}
      </nav>
      <section key={id + tab}>
        {tab === "profile" ? (
          <>
            <h2>{maker.name}</h2>
            <form
              onSubmit={(e) => {
                const f = values(e);
                if (f("name") && f("bio"))
                  update({ ...maker, name: f("name"), bio: f("bio") });
              }}
            >
              <label>
                Workshop name
                <input required name="name" defaultValue={maker.name} />
              </label>
              <label>
                Skills and services
                <textarea required name="bio" defaultValue={maker.bio} />
              </label>
              <button>Save profile</button>
            </form>
          </>
        ) : tab === "showcase" ? (
          <>
            <h2>Products and projects</h2>
            <WorkList works={maker.works} />
            <h3>Add a work sample</h3>
            <form
              onSubmit={(e) => {
                const form = e.currentTarget;
                const f = values(e);
                if (!f("title") || !f("description")) return;
                update({
                  ...maker,
                  works: [
                    ...maker.works,
                    {
                      id: crypto.randomUUID(),
                      kind: f("kind") as Work["kind"],
                      title: f("title"),
                      description: f("description"),
                    },
                  ],
                });
                form.reset();
              }}
            >
              <label>
                Type
                <select name="kind">
                  <option>Product</option>
                  <option>Project</option>
                </select>
              </label>
              <label>
                Title
                <input required name="title" />
              </label>
              <label>
                Work description
                <textarea required name="description" />
              </label>
              <button>Add to showcase</button>
            </form>
          </>
        ) : (
          <>
            <h2>Client requests</h2>
            {!inbox.length && <p>No enquiries for this workshop yet.</p>}
            {inbox.map((e) => (
              <div key={e.id}>
                <Message e={e} name="Preview buyer" />
                {!e.reply && (
                  <form
                    onSubmit={(event) => {
                      const reply = values(event)("reply");
                      if (reply)
                        save({
                          ...market,
                          enquiries: market.enquiries.map((x) =>
                            x.id === e.id ? { ...x, reply } : x,
                          ),
                        });
                    }}
                  >
                    <label>
                      Reply to buyer
                      <textarea name="reply" required />
                    </label>
                    <button>Send reply</button>
                  </form>
                )}
              </div>
            ))}
          </>
        )}
      </section>
    </>
  );
}
