// Répartition choisie de par_championnat : deux championnats par shard.
// 256 Mo : un championnat (environ 143 Mo) tient alors dans un chunk et peut être déplacé.
const ns = "scoutgraph_sharding.par_championnat", config = db.getSiblingDB("config");
printjson(db.adminCommand({ configureCollectionBalancing: ns, chunkSize: 256 }).ok);
const uuid = config.collections.findOne({ _id: ns }).uuid;
config.chunks.find({ uuid, jumbo: true }).toArray().forEach(c => db.adminCommand({ clearJumboFlag: ns, bounds: [c.min, c.max] }));
printjson(db.adminCommand({ moveRange: ns, min: { competition_id: 12 }, max: { competition_id: MaxKey }, toShard: "shard2" }).ok);
