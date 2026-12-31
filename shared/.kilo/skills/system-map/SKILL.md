---
name: system-map
description: "Best practices for designing, building, and reviewing system topology maps. Use when: adding nodes, edges, actors, external systems, or groups to a system map; fixing overlapping lanes, frames, or labels; making edge direction unambiguous; or verifying a map change with real-browser screenshots."
---

# System Map — Honest, Readable Topology

Keep this skill system-agnostic and implementation-agnostic. Record practices, checks, and failure modes. Do not record one system's coordinates, names, lane numbers, or deployment details here; those belong in that system's own docs.

## When to Use

- Adding or moving a node, edge, group frame, lane, or label on a system map
- Changing the code that produces topology data or the code that renders it
- Adding a component, client, user actor, external system, or infrastructure element to the picture
- Reviewing a map change or a confusing map screenshot

## Honest Nodes

- A component node exists only when that component is really present in the running system. Never draw a placeholder node for an absent component.
- A flow node (for example a queue or topic) exists only between a present producer and a present consumer of that flow.
- Infrastructure edges point only at infrastructure that is really present.
- An external managed system is visually distinct from deployable components and defined as external in the legend and intro text. Draw edges to it only where a real mechanism exists. Never invent health, capacity, or traffic figures for it.
- A user actor (a person using a client) is visually distinct from components and defined as a user, not a component, in the legend and intro text. Show actors when the entry point they use is present.
- Components the map builder cannot classify still render, in an honest unmapped or fallback group. Never drop a real component silently.

## Direction and Edges

- Every edge carries an arrowhead in the direction of the call, request, or flow. Routing alone never shows direction. A long perimeter route without arrowheads reads backwards.
- Edge style encodes kind. Keep a legend beside the map that names every line style, and keep legend, intro text, and styles in sync when a kind changes.
- Default visibility separates signal from detail:
  - Primary flows and actor entry edges are always visible, so a reader sees
    where users enter and how the main flows move without selecting anything.
  - Secondary edges (detail calls, storage connections) appear on selection.
  - Edges fully implied by a collapsed flow (for example producer-to-bus edges
    already drawn as producer-to-topic flows) stay hidden.
- Selection highlights connected edges and dims the rest. Edge labels appear on selection over the lines, never as boxes that cover node borders. Highlighted edges paint after (over) the other edges, so a selected line stays visible where routes share a trunk segment or cross; with no selection the paint order is the plain list order.
- A reader can also select one line directly: clicking a line highlights only that line, shows its label, and dims the rest, with node selection cleared. Clicking the same line again clears the highlight. Thin strokes need a fat invisible hit area over the visible line so the click target is forgiving at normal zoom, and hover thickens the visible line so the target reads before the click. A drag that starts on a line still pans and must not select the line on release. Clicking empty space clears both node and line selections; node and line clicks stop propagation so they never fall through to the background clear, and a pan release must not clear either.
- Label collisions are defects. Parallel lanes must stay far enough apart that midpoint labels do not stack or touch at normal zoom.

## Layout

- Positions are fixed. The layout stays stable while inventory changes; new elements join known slots or the honest fallback group instead of reflowing the map.
- Route edges orthogonally through shared lanes. Document each lane in the routing code with its reason, so a later change does not silently reuse a lane that another edge depends on.
- Groups and frames:
  - Frames never overlap each other or any node. Compute frame bounds from
    content; never eyeball them.
  - Frame geometry that depends on member count varies with that count. Check
    separation at the minimum and maximum plausible counts, not only at the
    count on your machine.
  - A frame caption must not sit under content. Check caption position against
    the first element inside the frame.
- Side-by-side frames that form one band share their top and bottom edges. Matched heights read as one section and keep entry lanes horizontal.
- Place an actor group beside the entry node its edges target. Entry edges then take the shortest path — about one bend through the gap between frames — instead of running the width of the map and crossing other groups.
- Converging entries: when several edges arrive from the same side into one node, merge them into one junction, like a UML generalization tree. Each branch runs from its source box to a shared junction point with no arrowhead of its own; a single trunk segment then carries the one arrowhead into the node border. One junction per entry side. Branches stay separated until the junction, so the picture reads as many boxes flowing into one entry, not as parallel arrows crowding the border. Suppress the marker on branch edges; exactly one edge owns the trunk and its arrowhead.
- Merge whole line groups, in both directions: when several boxes connect to one shared box, every line between them joins one junction network. Same-direction lines merge into one trunk with one arrowhead; opposite-direction lines join the same junction lane and arrow into their own target box, never as separate parallel lines hugging the border. Separate parallel lines between the same pair of boxes are a defect.
- Centered shared boxes: a box that connects to a group of boxes sits centered over the midpoint of that group, above or beside it, with its trunk on its own border midpoint aligned to the group midpoint. Branches then mirror left and right with equal lengths and equal angles. A shared box parked over one member of its group, with lines fanning asymmetrically, is a defect.
- Symmetry and centering everywhere, as far as the diagram allows: entry points sit on the midpoint of the border they enter; a junction segment extends equally above and below its trunk; parallel branches sit equidistant from the entry axis; paired elements (frames, rows, approach lengths) mirror each other. An asymmetric junction or an off-center entry — a long tail on one side and a short stub on the other — reads as a drawing error even when the topology is correct. When symmetry constraints conflict (branch spacing versus node center versus captions), adjust the whole diagram — move rows, frames, and lanes together — until every entry is centered and every junction is symmetric. Accept a compromise only when a hard constraint (no overlap, caption clearance, frame separation) makes full symmetry impossible, and keep the compromise itself symmetric.
- Caption clearance and visual niceness are requirements, not polish: no line, arrowhead, or label ever strikes through subtitle or caption text. Give every caption its own clear band, or place it beside its box where no line passes. Leave breathing room around text — a subtitle crowded between a border and a lane reads as a defect at any zoom. Check captions in both default and selected states, because selection reveals more lines.
- Shared perimeter routing is acceptable when it avoids crossings, but its shared segments look like a frame border. Arrowheads at each drop-in point are what make direction readable there.
- Every lane must stay clear of frames and boxes it does not enter. A lane through a box or across a frame border is a defect, even when the line is drawn underneath the box.
- Lines run in straight segments only: every segment is horizontal or vertical. Never draw one diagonal line straight across between two boxes at different heights; the shortcut cuts through every third box between its endpoints.
- Route around boxes, never through them: when the direct orthogonal path at the target height would pass through a third box, drop to a clear lane below or above the row, travel along the lane past the intervening boxes, and enter the target box on the border facing the source. Check the lane against every box it passes, including the subtitle under each box.
- Judge routing in the dimmed state too: a line behind a dimmed or translucent box still passes through that box, and the dimmed fill reveals it.

## Actors and Client Paths

- Show entry actors in the default view with always-visible edges into the real entry points. Uploading actors to a selection-only view hides where users enter.
- Draw an actor edge only for a path that exists in code or deployment. Verify the client configuration and the entry routing before adding the edge.
- When a client has two real paths (one primary in the deployed topology, one used in development or fallback), draw the deployed path as the always-visible client edge and the secondary path as selection-only detail edges.
- Keep actor labels short enough for their boxes. Define box kinds once in the legend and intro text; do not repeat per-box subtitles under every box of a kind.

## Data and Renderer Ownership

- Topology data production and map rendering may live in different deployables. Version skew between them produces a plausible but wrong map: new chrome with old data, or new data in an old layout.
- When either side changes, deploy or roll out both sides together, and verify the live map shows the new elements before declaring the change done.
- Keep the completeness rule mechanical: a catalog of known flows checked by an automated test beats a hand-maintained picture. Fail the build when a known flow has no catalog entry or an explicit exclusion.

## Verification

Automated tests prove shape. Screenshots prove readability. Both are required.

1. **Shape tests** over the topology data: presence and absence of nodes per inventory state, edge endpoints and kinds, no edges to absent components, catalog completeness.
2. **Browser tests** over the rendered map: actors and entry edges visible with no selection, selection highlights connected edges, pan and zoom behave, the map fills its frame.
3. **Manual real-browser screenshot check**: run the page in a real browser with a realistic payload that includes every node class — mapped components, unmapped fallback components, actors, external systems, and infrastructure. Screenshot the default view and at least one selected view. A payload that omits a node class cannot reveal that class's collisions; an omitted-group screenshot once hid a lane-through-boxes defect.
4. **Defect inspection** in every screenshot: overlapping frames, lanes through boxes, clipped or colliding labels, arrowheads pointing the wrong way, unreadable contrast, overflow, elements in the wrong state, captions under content. Fix defects in the same change and re-screenshot.
5. Delete temporary screenshot scratch tests before finishing. Keep durable coverage in the permanent suites.

## Review Questions

- Does every node correspond to a present component, a real external system, or a user actor defined in the legend?
- Does every edge name a real mechanism, and does its arrowhead point the right way?
- Can a reader tell where users enter without selecting anything?
- Do side-by-side frames share top and bottom edges? Does each entry edge take a short path with about one bend?
- When several lines enter one node from the same side, do they merge at a clean junction into one trunk with a single arrowhead, or do separate arrowheads crowd and merge into one blob at the border?
- Is a box connected to several boxes centered over their midpoint, with all same-direction lines merged into one junction network and no separate parallel lines between the same boxes?
- Is each junction symmetric around its trunk, with equal extensions and equal branch lengths? Is every entry centered on its border midpoint, with branches equidistant from the entry axis? If not, was the whole diagram adjusted (rows, frames, lanes) to make it so?
- Does any line run diagonally, or pass through a box it does not enter — including behind a dimmed box? Does every detour lane clear each intervening box border and subtitle?
- Does any line, arrowhead, or label strike through caption or subtitle text in either the default or the selected view? Does every caption have its own clear band with breathing room?
- Do frames stay separated at the minimum and maximum group sizes?
- Did the screenshot evidence include every node class and a selected view?
- Are the data side and the rendering side both live at the same version?
