#if WORLDPILOT
using System;
using HarmonyLib;
using VpAirfields.Logic;

namespace EarthTransport.Latvia;

internal static class Coastal
{
    // A smaller strip still needs a useful run and two full native overruns.
    const int Minimum = 120;
    const int Overrun = SiteSpec.Overrun;

    internal static void Install(Harmony h) =>
        h.Patch(AccessTools.Method(typeof(Survey), nameof(Survey.Evaluate)),
            postfix: new HarmonyMethod(typeof(Coastal), nameof(Reconsider)));

    // SiteJob has already checked the entire reserved area for foreign claims
    // and buildings. Keep that reservation, frame, apron, width and cell key.
    static void Reconsider(SiteSpec __0, TerrainSample __1, SiteParams __2, ref SurveyResult __result)
    {
        var plan = LatviaPlan.Current;
        var s = __0;
        if (__result.Ok || __result.WaterShare > 0.35 || plan == null || plan.Scale != 10 ||
            !plan.Fields.TryGetValue((s.CellX, s.CellZ), out var known) ||
            !ReferenceEquals(s, known)) return;
        int index = Array.IndexOf(plan.Airports, s);
        if (index < 0 || plan.Data.airports[index].sid < 9000000) return;
        var approved = Fit(s, __1, __2);
        string code = plan.Data.airports[index].code;
        if (approved == null)
        {
            plan.Log($"{code} coastal survey: no dry strip of at least {Minimum} blocks.");
            return;
        }
        plan.Log($"{code} coastal survey: native approval for {approved.RunwayLength} blocks " +
                 $"[{approved.RunwayU0}, {approved.RunwayU1}) at Y={approved.Y}.");
        __result = approved;
    }

    // For a strip shorter than MinRunway, VP uses the median under the entire
    // strip and requires every column, including both overruns, to pass at that
    // height. Prefix totals let us check every possible position and length
    // without allocating a terrain sample or sorting heights for each trial.
    static SurveyResult Fit(SiteSpec s, TerrainSample t, SiteParams p)
    {
        int n = t.SizeU, depth = t.SizeV;
        int maximum = Math.Min(s.PlannedLength, p.MinRunway) - 1;
        if (maximum < Minimum || t.UMin != s.UMin || t.VMin != s.VMin ||
            n != s.UMax - s.UMin || depth != s.VMax - s.VMin) return null;

        int low = int.MaxValue, high = int.MinValue;
        var unsafeColumn = new bool[n];
        for (int u = 0; u < n; u++)
        for (int v = 0; v < depth; v++)
        {
            if (t.Blocked[u, v] || t.Water[u, v]) unsafeColumn[u] = true;
            else
            {
                low = Math.Min(low, t.Height[u, v]);
                high = Math.Max(high, t.Height[u, v]);
            }
        }
        if (low > high) return null;
        int levels = high - low + 1;
        var cumulative = new int[n + 1, levels];
        var rejected = new int[n + 1, levels];
        var counts = new int[levels];
        for (int u = 0; u < n; u++)
        {
            Array.Clear(counts);
            if (!unsafeColumn[u])
                for (int v = 0; v < depth; v++) counts[t.Height[u, v] - low]++;
            for (int j = 1; j < levels; j++) counts[j] += counts[j - 1];
            for (int j = 0; j < levels; j++)
            {
                cumulative[u + 1, j] = cumulative[u, j] + counts[j];
                int below = j > p.MaxGrade ? counts[j - p.MaxGrade - 1] : 0;
                int above = depth - counts[Math.Min(levels - 1, j + p.MaxGrade)];
                bool bad = unsafeColumn[u] || below + above > depth / 20;
                rejected[u + 1, j] = rejected[u, j] + (bad ? 1 : 0);
            }
        }

        // Longest dry strip wins. Resolve ties nearest the planned centre.
        for (int length = maximum; length >= Minimum; length--)
        {
            int best = -1, distance = int.MaxValue;
            for (int start = Overrun; start + length + Overrun <= n; start++)
            {
                int end = start + length;
                int shift = Math.Abs(t.UMin + start + length / 2);
                if (shift >= distance) continue;
                int lo = 0, hi = levels - 1;
                while (lo < hi)
                {
                    int mid = (lo + hi) / 2;
                    if (cumulative[end, mid] - cumulative[start, mid] > length * depth / 2) hi = mid;
                    else lo = mid + 1;
                }
                if (rejected[end + Overrun, lo] != rejected[start - Overrun, lo]) continue;
                best = start;
                distance = shift;
            }
            if (best < 0) continue;
            // The temporary specification isn't registered, so this second
            // native evaluation cannot enter the fallback again.
            var trial = new SiteSpec { Width = s.Width, Size = s.Size, PlannedLength = length };
            var crop = new TerrainSample(trial.UMin, t.VMin, length + 2 * Overrun, depth);
            int first = (best - Overrun) * depth;
            Array.Copy(t.Height, first, crop.Height, 0, crop.Height.Length);
            Array.Copy(t.Water, first, crop.Water, 0, crop.Water.Length);
            Array.Copy(t.Blocked, first, crop.Blocked, 0, crop.Blocked.Length);
            var result = Survey.Evaluate(trial, crop, p);
            if (!result.Ok || result.RunwayLength != length) continue;
            int offset = t.UMin + best - Overrun - trial.UMin;
            result.RunwayU0 += offset;
            result.RunwayU1 += offset;
            return result;
        }
        return null;
    }
}
#endif
