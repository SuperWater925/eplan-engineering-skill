// @tool     interruption_audit
// @desc     Audit InterruptionPoints across the project: cross-references (24300/24301), odd non-star chains, orphan breakpoints, and page-edge margin clipping risks.
// @schema   1
// @arg      name          string  optional   Substring filter on interruption point name (case-insensitive)
// @arg      right_safe_x  number  optional   Max safe X for right-facing BP#0 before frame edge (default 398.0)
// @arg      left_safe_x   number  optional   Min safe X for left-facing BP#4 before frame edge (default 16.0)
// @writes   false
// @needs    session
using System;
using System.Collections.Generic;
using System.Linq;
using Eplan.EplApi.DataModel;
using EplanMcp.Eplan;
using EplanMcp.Scripting;

public static class Script
{
    public static object Run(ScriptContext ctx)
    {
        var project = ctx.RequireProject();
        string? nameFilter = ctx.Args.String("name");
        double rightSafeX = ctx.Args.Number("right_safe_x", 398.0);
        double leftSafeX = ctx.Args.Number("left_safe_x", 16.0);

        var allRows = new List<Dictionary<string, object?>>();
        var orphans = new List<Dictionary<string, object?>>();
        var edgeWarnings = new List<Dictionary<string, object?>>();
        var byGroup = new Dictionary<string, List<Dictionary<string, object?>>>(StringComparer.OrdinalIgnoreCase);

        foreach (var page in Pages.All(project))
        {
            ctx.Budget.Check();
            string pageName = Safe.Text(() => page.Name) ?? "";
            foreach (var placement in Pages.Placements(page))
            {
                if (!(placement is InterruptionPoint ip)) continue;

                string name = Safe.Text(() => ip.Name) ?? "";
                string visName = Safe.Text(() => ip.VisibleName) ?? "";
                if (!string.IsNullOrEmpty(nameFilter))
                {
                    bool hit = name.IndexOf(nameFilter, StringComparison.OrdinalIgnoreCase) >= 0
                            || visName.IndexOf(nameFilter, StringComparison.OrdinalIgnoreCase) >= 0;
                    if (!hit) continue;
                }

                int variant = Safe.Get(() => ip.SymbolVariant?.VariantNr ?? -1, -1);
                double x = Safe.Get(() => Math.Round(ip.Location.X, 2), 0.0);
                double y = Safe.Get(() => Math.Round(ip.Location.Y, 2), 0.0);
                bool isStar = Safe.Get(() => ip.IsStarSource, false);
                string? xref = PropertyReader.Read(ip, 24300);
                string? xrefFull = PropertyReader.Read(ip, 24301);

                var row = new Dictionary<string, object?>
                {
                    ["page"] = pageName,
                    ["name"] = name,
                    ["visible_name"] = visName,
                    ["variant"] = variant,
                    ["x"] = x,
                    ["y"] = y,
                    ["is_star_source"] = isStar,
                    ["xref"] = xref ?? "",
                    ["xref_full"] = xrefFull ?? "",
                };
                allRows.Add(row);

                string groupKey = string.IsNullOrEmpty(name) ? visName : name;
                if (!byGroup.TryGetValue(groupKey, out var list))
                {
                    list = new List<Dictionary<string, object?>>();
                    byGroup[groupKey] = list;
                }
                list.Add(row);

                if (string.IsNullOrEmpty(xref))
                    orphans.Add(row);

                if (variant == 0 && x > rightSafeX)
                {
                    edgeWarnings.Add(new Dictionary<string, object?>(row)
                    {
                        ["reason"] = "right-facing BP#0 exceeds right_safe_x (" + rightSafeX + ")",
                    });
                }
                else if (variant == 4 && x < leftSafeX)
                {
                    edgeWarnings.Add(new Dictionary<string, object?>(row)
                    {
                        ["reason"] = "left-facing BP#4 is below left_safe_x (" + leftSafeX + ")",
                    });
                }
            }
        }

        var oddNonStarGroups = new List<object>();
        var groups = new List<object>();
        foreach (var kv in byGroup.OrderBy(k => k.Key, StringComparer.OrdinalIgnoreCase))
        {
            bool hasStar = kv.Value.Any(r => r["is_star_source"] is bool b && b);
            bool isOddNonStar = !hasStar && (kv.Value.Count % 2 != 0);
            var info = new Dictionary<string, object?>
            {
                ["name"] = kv.Key,
                ["count"] = kv.Value.Count,
                ["has_star_source"] = hasStar,
                ["odd_non_star"] = isOddNonStar,
                ["items"] = kv.Value,
            };
            groups.Add(info);
            if (isOddNonStar) oddNonStarGroups.Add(info);
        }

        bool passed = oddNonStarGroups.Count == 0 && orphans.Count == 0 && edgeWarnings.Count == 0;
        return new Dictionary<string, object?>
        {
            ["project"] = project.ProjectFullName,
            ["name_filter"] = nameFilter,
            ["right_safe_x"] = rightSafeX,
            ["left_safe_x"] = leftSafeX,
            ["total_breakpoints"] = allRows.Count,
            ["group_count"] = groups.Count,
            ["passed"] = passed,
            ["odd_non_star_groups"] = oddNonStarGroups,
            ["orphan_breakpoints"] = orphans,
            ["edge_margin_warnings"] = edgeWarnings,
            ["groups"] = groups,
        };
    }
}
