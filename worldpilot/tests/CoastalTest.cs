using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using EarthTransport.Latvia;
using HarmonyLib;
using VpAirfields.Logic;

namespace EarthTransport.Latvia
{
    sealed class LatviaPlan
    {
        internal static readonly LatviaPlan Current = new();
        internal readonly int Scale = 10;
        internal readonly Dictionary<(int, int), SiteSpec> Fields = new();
        internal readonly SiteSpec[] Airports = new SiteSpec[1];
        internal sealed class Site { internal string code = "TEST"; internal int sid = 9000001; }
        internal readonly (Site[] airports, int unused) Data = (new[] { new Site() }, 0);
        internal void Log(string value) => Console.WriteLine(value);
    }
}

class CoastalTest
{
    static void Main(string[] args)
    {
        AppDomain.CurrentDomain.AssemblyResolve += (_, e) =>
        {
            foreach (string dir in args[..3])
            {
                string file = Path.Combine(dir, new AssemblyName(e.Name).Name + ".dll");
                if (File.Exists(file)) return Assembly.LoadFrom(file);
            }
            return null;
        };
        Run(args);
    }

    static void Check(bool ok, string label)
    {
        if (!ok) throw new Exception(label);
    }

    static void Run(string[] args)
    {
        var plan = LatviaPlan.Current;
        var s = new SiteSpec {
            AxisX = false, Side = -1, PlannedLength = 380, Width = 28, Size = SiteSize.Medium,
            CellX = 17, CellZ = 23, CenterX = 100, CenterZ = 120
        };
        plan.Airports[0] = s;
        plan.Fields.Add((s.CellX, s.CellZ), s);
        var p = new SiteParams();
        TerrainSample Sample(int first, int count)
        {
            var t = new TerrainSample(s.UMin, s.VMin, s.UMax - s.UMin, s.VMax - s.VMin);
            for (int i = 0; i < t.SizeU; i++)
            for (int j = 0; j < t.SizeV; j++)
            {
                t.Height[i, j] = 120;
                t.Blocked[i, j] = i < first || i >= first + count;
            }
            return t;
        }
        var h = new Harmony("earthtransport.test.coastal");
        var west = Sample(0, 165);
        Check(!Survey.Evaluate(s, west, p).Ok, "Control expected rejection");
        Coastal.Install(h);
        try
        {
            Check(Survey.Evaluate(s, Sample(0, 420), p).RunwayLength == 380, "Original success changed");
            plan.Data.airports[0].sid = 500;
            Check(!Survey.Evaluate(s, west, p).Ok, "European plan changed");
            plan.Data.airports[0].sid = 9000001;
            var left = Survey.Evaluate(s, west, p);
            Check(left.Ok && left.RunwayLength == 125 && left.RunwayU0 == -190, "Left edge");
            var right = Survey.Evaluate(s, Sample(260, 160), p);
            Check(right.Ok && right.RunwayLength == 120 && right.RunwayU1 == 190, "Right edge");
            Check(!Survey.Evaluate(s, Sample(0, 159), p).Ok, "Runway below minimum");
            var wet = Sample(0, 165);
            wet.Water[90, 0] = true;
            Check(!Survey.Evaluate(s, wet, p).Ok, "Wet apron");
            var steep = Sample(0, 165);
            for (int i = 0; i <= steep.SizeV / 20; i++) steep.Height[90, i] += p.MaxGrade + 1;
            Check(!Survey.Evaluate(s, steep, p).Ok, "Grade check");
            var coast = Sample(0, 420);
            for (int i = 200; i < coast.SizeU; i++)
            for (int j = 0; j < coast.SizeV; j++) coast.Water[i, j] = true;
            Check(!Survey.Evaluate(s, coast, p).Ok, "Whole-site water cap");
            Check(s.Width == 28 && s.PlannedLength == 380 && s.CenterX == 100 && s.CenterZ == 120 &&
                !s.AxisX && s.Side == -1 && p.MinRunway == 250, "Changed site or shared settings");
            if (args.Length > 3)
            {
                using var f = new BinaryReader(File.OpenRead(args[3]));
                int x0 = f.ReadInt32(), z0 = f.ReadInt32(), nx = f.ReadInt32(), nz = f.ReadInt32();
                s.AxisX = true;
                s.Side = 1;
                s.CenterX = int.Parse(args[4]);
                s.CenterZ = int.Parse(args[5]);
                var t = Sample(0, 420);
                for (int i = 0; i < t.SizeU; i++)
                for (int j = 0; j < t.SizeV; j++)
                {
                    int x = s.Frame.WX(i + t.UMin, j + t.VMin) - x0;
                    int z = s.Frame.WZ(i + t.UMin, j + t.VMin) - z0;
                    Check(x >= 0 && x < nx && z >= 0 && z < nz, "Incomplete sample extent");
                    f.BaseStream.Position = 16 + 2 * (z * nx + x);
                    int value = f.ReadInt16();
                    Check(value != 0, "Unmeasured terrain");
                    t.Height[i, j] = Math.Abs(value);
                    t.Water[i, j] = value < 0;
                }
                var fit = Survey.Evaluate(s, t, p);
                Check(fit.Ok && fit.RunwayLength >= 120, "Measured coastal terrain");
                for (int u = fit.RunwayU0 - 20; u < fit.RunwayU1 + 20; u++)
                for (int v = 0; v < t.SizeV; v++)
                    Check(!t.Water[u - t.UMin, v], "Measured water under strip or overrun");
                Console.WriteLine("Measured grid passed " + fit.Reason);
            }
        }
        finally { h.UnpatchAll(h.Id); }
        Console.WriteLine("Coastal checks passed.");
    }
}
