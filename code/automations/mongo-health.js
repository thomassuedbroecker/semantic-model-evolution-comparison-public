// SPDX-License-Identifier: Apache-2.0
const connection = new Mongo(`mongodb://127.0.0.1:${process.env.MONGODB_PORT}/?directConnection=true`);
const admin = connection.getDB('admin');
if (!admin.auth(process.env.MONGO_INITDB_ROOT_USERNAME, process.env.MONGO_INITDB_ROOT_PASSWORD)) quit(1);
try { admin.runCommand({replSetGetStatus: 1}); }
catch (error) {
  if (error.code !== 94) throw error;
  admin.runCommand({replSetInitiate: {_id: 'rs0', members: [{_id: 0, host: `localhost:${process.env.MONGODB_PORT}`}]}});
}
quit(admin.runCommand({hello: 1}).isWritablePrimary ? 0 : 1);
