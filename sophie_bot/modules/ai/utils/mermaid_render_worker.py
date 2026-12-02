import math
import resource
import sys
from xml.etree import ElementTree

import mmdr
import novasvg

_MAX_EDGE = 1400
_MAX_MEMORY_BYTES = 512 * 1024 * 1024
_THEME_CONFIG = """---
config:
  theme: redux-dark-color
  look: classic
  themeVariables:
    mainBkg: "#303038"
    nodeBorder: "transparent"
    nodeTextColor: "#E2DEE8"
    actorBorder: "transparent"
    actorTextColor: "#E2DEE8"
    actorLineColor: "#8E879C"
    signalColor: "#A69BB5"
    signalTextColor: "#E2DEE8"
    lineColor: "#A69BB5"
    textColor: "#E2DEE8"
    edgeLabelBackground: "#26222A"
---
"""
_CARD_STYLES = """
.flowchart .node > polygon.label-container { fill: #493B58; }
.flowchart .node > g.outer-path > path:first-child { fill: #324941; }
.flowchart .node .label-container,
.flowchart .node > g.outer-path > path { stroke: none !important; }
g.actor-man line,
g.actor-man circle { stroke: #A99ABB !important; }
g.actor-man circle { fill: #493B58 !important; }
"""
_ACTOR_FILLS = ("#4B3B33", "#324941", "#493B58", "#39435A")
_SVG_TAGS_WITH_RESOURCES = {"image", "feimage", "foreignobject"}


def main() -> int:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    soft_limit, hard_limit = resource.getrlimit(resource.RLIMIT_AS)
    if soft_limit == resource.RLIM_INFINITY or soft_limit > _MAX_MEMORY_BYTES:
        resource.setrlimit(resource.RLIMIT_AS, (_MAX_MEMORY_BYTES, hard_limit))

    svg = mmdr.render(_THEME_CONFIG + sys.stdin.read()).svg()
    # The rasterizer can read image paths from disk. Allow only local SVG fragment references.
    for element in ElementTree.fromstring(svg).iter():
        if element.tag.rsplit("}", 1)[-1].lower() in _SVG_TAGS_WITH_RESOURCES:
            return 1
        if any(
            name.rsplit("}", 1)[-1].lower() == "href" and not value.startswith("#")
            for name, value in element.attrib.items()
        ):
            return 1

    document = novasvg.Document.load_from_data(svg)
    if document is None:
        return 1
    document.apply_stylesheet(_CARD_STYLES)
    actor_colors: dict[str, str] = {}
    for actor in document.query_selector_all("rect.actor"):
        column = actor.get_attribute("x")
        fill = actor_colors.setdefault(column, _ACTOR_FILLS[len(actor_colors) % len(_ACTOR_FILLS)])
        actor.set_attribute("fill", fill)
        actor.set_attribute("stroke", "none")
    width, height = document.width, document.height
    if not all(math.isfinite(edge) and edge > 0 for edge in (width, height)):
        return 1
    scale = min(2, _MAX_EDGE / max(width, height))
    bitmap = document.render_to_bitmap(
        max(1, round(width * scale)), max(1, round(height * scale)), novasvg.Color("black")
    )
    sys.stdout.buffer.write(bitmap.to_png())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
