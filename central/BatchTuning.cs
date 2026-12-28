// Only compiled into the headless verification probe, never the play patch.
using System;
using System.IO;
using System.Data.Common;
using System.Threading;
using HarmonyLib;
using Vintagestory.API.Common;
using Vintagestory.API.Server;
using Vintagestory.Server;
using Vintagestory.Common.Database;

internal static class BatchTuning
{
    const string Owner="earthtransport.central.unplayed";
    static Harmony hooks;
    static SQLiteDBConnection target;

    // Hilbert order on 512-block regions. Nearby cells along the curve share
    // a boundary. Jobs retain their original coordinates and route traces.
    public static long Cell(int x,int z){
        x>>=9;z>>=9;
        long d=0;
        for(int s=1<<21;s>0;s>>=1){
            int a=(x&s)==0?0:1,b=(z&s)==0?0:1;
            d+=(long)s*s*((3*a)^b);
            if(b==0){
                if(a!=0){x=s-1-x;z=s-1-z;}
                (x,z)=(z,x);
            }
        }
        return d;
    }

    public static void Install(ICoreServerAPI api, string dir)
    {
        if(!File.Exists(Path.Combine(dir,"unplayed-lab-copy")) ||
           !File.Exists(Path.Combine(dir,"batch-tuning")))return;
        var server=api.World as ServerMain;
        var thread=AccessTools.Field(typeof(ServerMain),"chunkThread").GetValue(server);
        var game=AccessTools.Field(thread.GetType(),"gameDatabase").GetValue(thread);
        var db=AccessTools.Field(game.GetType(),"conn").GetValue(game) as SQLiteDbConnectionv2;
        if(db==null || db.IsReadOnly)throw new InvalidOperationException("Expected a writable V2 lab world");
        var connection=AccessTools.Field(typeof(SQLiteDBConnection),"sqliteConn").GetValue(db) as DbConnection;
        string expected=Path.GetFullPath(Path.Combine(dir,"..","Saves","default.vcdbs"));
        if(connection==null || !string.Equals(Path.GetFullPath(connection.DataSource),expected,StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Unexpected lab connection");
        // VS takes transactionLock for writes and bulk reads. Its single-chunk
        // and existence queries use the same connection without taking that lock.
        // Share the native reentrant lock, including when called within GetChunks.
        target=db;
        hooks=new Harmony(Owner);
        foreach(string method in new[]{"GetChunk","ChunkExists"}){
            var read=AccessTools.Method(typeof(SQLiteDbConnectionv2),method,new[]{typeof(ulong),typeof(DbCommand)});
            hooks.Patch(read,prefix:new HarmonyMethod(typeof(BatchTuning),nameof(BeforeRead)),
                finalizer:new HarmonyMethod(typeof(BatchTuning),nameof(AfterRead)));
        }
        hooks.Patch(AccessTools.Method(typeof(ServerMain),"Suspend",new[]{typeof(bool),typeof(int)}),
            prefix:new HarmonyMethod(typeof(BatchTuning),nameof(WaitForDisk)));
        lock(db.transactionLock){
            using var command=connection.CreateCommand();
            string Get(string name){
                command.CommandText="PRAGMA "+name;
                return Convert.ToString(command.ExecuteScalar());
            }
            if(!string.Equals(Get("journal_mode"),"wal",StringComparison.OrdinalIgnoreCase) || Get("synchronous")=="0")
                throw new InvalidOperationException("Lab must retain WAL and synchronous writes");
            // Cache and checkpoint policy are connection-local. No changes
            // to durability, the database schema, or the user's game settings.
            command.CommandText="PRAGMA cache_size=-262144";
            command.ExecuteNonQuery();
            command.CommandText="PRAGMA wal_autocheckpoint=8192";
            command.ExecuteNonQuery();
            api.Logger.Notification($"[LVFull] Lab database serialized, cache={Get("cache_size")}, WAL checkpoint={Get("wal_autocheckpoint")}, sync={Get("synchronous")}, extra terrain workers={((ChunkServerThread)thread).additionalWorldGenThreadsCount}");
        }
    }

    static void BeforeRead(SQLiteDBConnection __instance, out object __state)
    {
        __state=null;
        if(__instance!=target)return;
        var gate=__instance.transactionLock;
        Monitor.Enter(gate);
        __state=gate;
    }
    static void AfterRead(object __state){
        if(__state!=null)Monitor.Exit(__state);
    }
    static void WaitForDisk(bool newSuspendState,ref int maxWaitMilliseconds){
        if(newSuspendState && maxWaitMilliseconds==3000)maxWaitMilliseconds=20000;
    }
    public static void Close(){
        hooks?.UnpatchAll(Owner);
        hooks=null;target=null;
    }
}
