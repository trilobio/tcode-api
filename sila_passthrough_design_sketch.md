SiLA passthrough is designed to be easy to use from Python and JavaScript, not to be perfectly complete. Clients always have the option of talking directly to the SiLA server.
* It might be nice to implement a more direct passthrough, where you're sending actual SiLA commands with a normal SiLA client, but they're tunneled through the fleet controller, so that you can e.g. run SiLA commands from a laptop that's on a different network, and can only talk to the fleet controller. I think this is pretty unrelated to all of this.

Every command and event has the SiLA server address, port, and feature name in it.

Datatypes:
* SiLA datatypes are represented as Pydantic JsonValue, except in cases where we know the datatype at writing-schema-time, which is almost none.
* Everything gets represented as its Python equivalent, e.g. Real <-> float. Inf and NaN get stringed. Edge cases are up to the implementer.
* If the SiLA response is too large for socket.io, send a response with ok=False, and an EVT_SILA_ERROR. (If a client->server message is too large, the client's socket.io instance will fail, so it's up to it to catch that.)

Observable commands:
* Each should get its own stream. Current code has one subscription per [client, event message type], so unless we want dynamically-generated event message types (we don't), we'll need to change that. The good news is that SiLA basically has its own stream-management stuff, so we can mostly just reuse that.
    * When you run an observable command, you get a UUID.
    * You can choose to subscribe to the _Info stream, and then you'll get updates as EVT_SILA_INFO. Same for _Intermediate.
    * You can get Result by requesting it.

The Python client API will simplify stuff a bit. E.g. if you run an observable command, you'll get back a stream object, you don't have to manually subscribe.

No locking for now, but we can add it later.

Schemas:
* REQ_SILA_COMMAND
    * If unobservable, RESP_SILA_COMMAND will contain the response, or a timeout.
        * The timeout is because socket.io has its own timeout btwn request and response. If you get a timeout, you don't get to know what eventually happened, sorry.
        * The client should set a longer-than-default timeout for this req. Maybe 300s? The servicer times out after waiting a bit less, maybe 290s.
    * If observable, it'll return a handle ("command execution UUID") for a later subscribe or cancel call.
    * The server may send a lifetime, which says how long until the UUID expires. This gets passed through to the rt-api client.
* REQ_SILA_SUBSCRIBE(UUID or property name)
* EVT_SILA_INFO, EVT_SILA_INTERMEDIATE
    * Alongside the payload etc., this might contain an updated lifetime.
    * Both send a "finished" message when they're finished.
* REQ_SILA_CANCEL(UUID)
    * SiLA also has a "cancel everything" command, but we won't support it here.
* REQ_SILA_GET_RESULT(UUID)
* REQ_SILA_PROPERTY -- for unobservable. For observable, use REQ_SILA_SUBSCRIBE.
* and relevant RESPs, of course.
* EVT_SILA_ERROR.
    * Idk what this should look like on the inside. I think we should define it as we discover which errors actually happen.
    * Many errors will come in their respective RESP. For example, REQ_SILA_GET_RESULT on an unfinished command will return "not ready".
* Absent: REQ_SILA_GET_FEATURE_DEFINITION. If you're doing dynamic feature discovery, you should just do raw SiLA.

