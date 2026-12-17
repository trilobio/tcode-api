New real-time communication protocol between server (equivalent to TCode servicer's web API) and client (e.g. a python script, compare to ./scripts/*.py). Works over socket.io, but this repo doesn't care about that layer, we just want message schemas.

../2tcode-api has an earlier sketch, but I think this architecture is better.

Sketch:
* Message types are defined by schemas, like tcode.
    * Unlike tcode, there's no migration. Client and server must run the same version. We still include versions so that the error msgs make a little more sense.
* Each message only goes in one direction (server->client or client->server).
* Three categories:
    * Requests go from client to server. E.g. "run tcode command", "acquire robot locks", "subscribe to barometer data stream".
    * Responses go from server to client. Each request gets exactly one response, once the request is finished. For example, a request to run a tcode command returns a response once that tcode command has finished executing.
    * Events go from server to client. No response required. E.g. get user input, report an error, sensor data.
* Data streams:
    * Some types of reading gets their own stream, which the client can (un)subscribe to. E.g. "barometer data reading".
    * There's a soft guarantee that clients won't get a ton of event traffic unless they subscribe to sensors.
* All contain timestamps. Important for lining readings up with tcode.
* If the server doesn't hear any message from a particular client ID for [30 seconds?], it unlocks all robots that it had locked. I think this is actually the only is-client-connected state we have to track.
* TCode is always streamed.
    * There's no concept of "scheduled". You can't pause or unpause. Only send commands when you want them to happen!
    * If you wanna start a script and then put your laptop to sleep, you do this by uploading a .tc to the web UI, which is running on the fleet controller. You press start, it starts streaming commands to the servicer.
    * There's no requirement to wait for the response before sending the next request.
        * This way, when we're running a bunch of fast tcode commands, we don't have to wait many round*trips.
        * Of course, the client is taking the risk that if command N fails, commands N+1 thru N+M will still try to run. If the failure was visible to the servicer, they'll all fail with "servicer stopped" or similar. If not (e.g. failed to aspirate liquid), they'll run as usual.
    * You can `REQ_ESTOP` to stop in*flight commands, but obv not intended to be the normal path.
* Eventually, multiple clients can run tcode at the same time.
    * I think it kinda almost works, with some problems:
        * One servicer error stops everyone.
        * Race conditions e.g. between CREATE_LABWARE and ADD_LABWARE.
        * user_input_request either goes to everyone or needs to get routed.
    * In the short term, just trust that people won't do this. 
* Requests:
    * REQ_RUN_TCODE_CMD, containing an entire tcode command inside it.
    * REQ_ACQUIRE_ROBOT_LOCKS, REQ_RELEASE_ROBOT_LOCKS
    * REQ_JOG_CARTESIAN
    * REQ_SUBSCRIBE, REQ_UNSUBSCRIBE
        * Takes event type as an argument
    * REQ_CLEAR_ERROR, with some kind of ID to identify the error. REQ_CLEAR_ALL_ERRORS would be a good 80/20 early on.
    * REQ_ESTOP
        * Only functional once we have digital e-stops.
        * Not intended for "normal" use.
    * REQ_HEARTBEAT. "Hey server, I have nothing to say, but I'm still here, don't free my locks"
    * Some stuff to get robot ID's and fleet geometry; I think the UI <-> tcode servicer currently do a kind of hacky version of this.
    * etc.
* Responses:
    * RESP_TCODE_CMD, containing the command ID (so you can tell which goes with which), command type (e.g. "ADD_LABWARE"), boolean success, error string.
    * Most tcode commands just respond with a RESP_TCODE_CMD, since most only need to return that info. Some have their own subclasses, e.g. RESP_MOVE_GRIPPER might have some data about how much force the gripper feels, and whether or not it was a successful grab.
    * RESP_USER_INPUT_REQUEST
    * etc.
* Events:
    * EVT_SERVER_ERROR
    * EVT_BAROMETER, which might carry one or eight readings, and probably also carries pipette ID, even though technically that's derivable from other info.
    * EVT_FTS, raw force-torque sensor data.
    * etc.
