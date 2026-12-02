// @tool     corridor_inspect
// @desc     Inspect symbols, interruption points, texts, and optional lines within a coordinate corridor across one or more pages in one call.
// @schema   1
// @arg      page           string  optional   Exact page name (e.g. /1)
// @arg      pages          list    optional   List of exact page names (e.g. ["/1","/2","/3"])
// @arg      x_min          number  optional   Minimum X coordinate filter
// @arg      x_max          number  optional   Maximum X coordinate filter
// @arg      y_min          number  optional   Minimum Y coordinate filter
// @arg      y_max          number  optional   Maximum Y coordinate filter
// @arg      include_lines  bool    optional   Include graphical Line segments in the corridor (default true)
// @arg      max_per_page   int     optional   Max items per kind per page (default 500)
// @writes   false
// @needs    session
using System;
using System.Collections.Generic;
using System.Linq;
using Eplan.EplApi.DataModel;
using Eplan.EplApi.DataModel.Graphics;
using EplanMcp.Eplan;
using EplanMcp.Scripting;

public static class Script
{
    public static object Run(ScriptContext ctx)
    {
        var project = ctx.RequireProject();
        string? singlePage = ctx.Args.String("page");
        var pageList = ctx.Args.List("pages").Where(p => !string.IsNullOrWhiteSpace(p)).ToList();
        if (!string.IsNullOrWhiteSpace(singlePage)) pageList.Add(singlePage);

        if (pageList.Count == 0)
            return new { error = "Provide 'page' or 'pages' to inspect specific pages." };

        bool hasXMin = ctx.Args.Has("x_min");
        bool hasXMax = ctx.Args.Has("x_max");
        bool hasYMin = ctx.Args.Has("y_min");
        bool hasYMax = ctx.Args.Has("y_max");
        double xMin = hasXMin ? ctx.Args.Number("x_min") : double.NegativeInfinity;
        double xMax = hasXMax ? ctx.Args.Number("x_max") : double.PositiveInfinity;
        double yMin = hasYMin ? ctx.Args.Number("y_min") : double.NegativeInfinity;
        double yMax = hasYMax ? ctx.Args.Number("y_max") : double.PositiveInfinity;
        bool includeLines = ctx.Args.Has("include_lines") ? ctx.Args.Bool("include_lines") : true;
        int maxPerPage = (int)Math.Max(1, ctx.Args.Int("max_per_page", 500));

        var wantedPages = new List<Page>();
        var missingPages = new List<string>();
        var allPages = Pages.All(project);
        foreach (string req in pageList.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            var match = allPages.FirstOrDefault(p => Pages.Matches(p, req));
            if (match != null) wantedPages.Add(match);
            else missingPages.Add(req);
        }

        var pageResults = new List<object>();
        foreach (var pg in wantedPages)
        {
            ctx.Budget.Check();
            var ips = new List<object>();
            var symbols = new List<object>();
            var texts = new List<object>();
            var lines = new List<object>();

            foreach (var pl in Pages.Placements(pg))
            {
                if (pl is Line ln)
                {
                    if (!includeLines || lines.Count >= maxPerPage) continue;
                    double lx1 = Safe.Get(() => ln.StartPoint.X, 0.0);
                    double ly1 = Safe.Get(() => ln.StartPoint.Y, 0.0);
                    double lx2 = Safe.Get(() => ln.EndPoint.X, 0.0);
                    double ly2 = Safe.Get(() => ln.EndPoint.Y, 0.0);
                    if (Math.Max(lx1, lx2) < xMin || Math.Min(lx1, lx2) > xMax) continue;
                    if (Math.Max(ly1, ly2) < yMin || Math.Min(ly1, ly2) > yMax) continue;
                    lines.Add(new
                    {
                        x1 = Math.Round(lx1, 2),
                        y1 = Math.Round(ly1, 2),
                        x2 = Math.Round(lx2, 2),
                        y2 = Math.Round(ly2, 2),
                    });
                    continue;
                }

                double x = Safe.Get(() => pl.Location.X, 0.0);
                double y = Safe.Get(() => pl.Location.Y, 0.0);
                if (x < xMin || x > xMax || y < yMin || y > yMax) continue;

                if (pl is InterruptionPoint ip)
                {
                    if (ips.Count >= maxPerPage) continue;
                    ips.Add(new
                    {
                        name = Safe.Text(() => ip.Name) ?? "",
                        visible_name = Safe.Text(() => ip.VisibleName) ?? "",
                        variant = Safe.Get(() => ip.SymbolVariant?.VariantNr ?? -1, -1),
                        x = Math.Round(x, 2),
                        y = Math.Round(y, 2),
                        is_star_source = Safe.Get(() => ip.IsStarSource, false),
                        xref = PropertyReader.Read(ip, 24300) ?? "",
                    });
                }
                else if (pl is SymbolReference sr)
                {
                    if (symbols.Count >= maxPerPage) continue;
                    symbols.Add(new
                    {
                        symbol = Safe.Text(() => sr.SymbolVariant?.Parent?.Name) ?? "",
                        variant = Safe.Get(() => sr.SymbolVariant?.VariantNr ?? -1, -1),
                        x = Math.Round(x, 2),
                        y = Math.Round(y, 2),
                    });
                }
                else if (pl is Text tx)
                {
                    if (texts.Count >= maxPerPage) continue;
                    string txt = Safe.Text(() => tx.GetDisplayString()) ?? "";
                    if (string.IsNullOrWhiteSpace(txt)) continue;
                    texts.Add(new
                    {
                        text = txt.Replace("\r", "").Replace("\n", "\\n"),
                        x = Math.Round(x, 2),
                        y = Math.Round(y, 2),
                    });
                }
            }

            pageResults.Add(new
            {
                page = Safe.Text(() => pg.Name) ?? "",
                interruption_points = ips,
                symbols,
                texts,
                lines,
            });
        }

        return new
        {
            project = project.ProjectFullName,
            missing_pages = missingPages,
            corridor = new
            {
                x_min = hasXMin ? (double?)xMin : null,
                x_max = hasXMax ? (double?)xMax : null,
                y_min = hasYMin ? (double?)yMin : null,
                y_max = hasYMax ? (double?)yMax : null,
            },
            pages = pageResults,
        };
    }
}
