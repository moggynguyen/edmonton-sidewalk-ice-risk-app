# Distinctness Statement

This individual project shares a real structural pattern with my group
project, an Edmonton Fire Rescue Incident Duration & Workload Monitor:
both compare current activity against a historical norm at a neighbourhood
grain and flag deviations for an operations decision-maker, and both treat
honest labelling and explicit refusals as features. I name that similarity
plainly rather than hide it. The projects differ in nearly everything
underneath that pattern. They serve different city departments making
different decisions — the group project helps an EFRS operations
performance lead see how long events tie up crews and where that workload
concentrates, its centre of gravity a comparison of duration and volume
against a five-year norm (with a simple volume extrapolation as a
secondary layer); this workspace helps the Snow & Ice Control operations
lead position sidewalk crews *before* tomorrow's complaints arrive, its
core output a forward-looking next-48-hour ranking conditioned on a live
Environment Canada forecast feed. The core data is entirely disjoint: the
group project is built on one dataset (~946K fire dispatch records); this
project integrates five (311 snow-on-walk complaints, hourly weather with
documented gaps, the live forecast feed, 384K building rooflines, and
neighbourhood boundary polygons), and its evaluation is a held-out
backtest against a naive baseline rather than descriptive norm comparison.
Most substantively, this project required polygon-level spatial data
engineering the fire project never needed — its map plotted neighbourhood
centroid coordinates already present in the source data, whereas this
project parses WKT geometry, projects to a metric CRS, assigns 384K
building centroids into 407 neighbourhood polygons for a rooftop-area
density feature, runs a name-based join with an audited 2.9% exclusion,
and exports a choropleth-ready GeoJSON layer for the map interface. The
shared skeleton is a monitoring pattern; the data, mechanism, engineering,
and decision it supports are its own.
