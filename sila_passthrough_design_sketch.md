The purpose of SiLA passthrough is to allow SiLA commands to be scheduled and run at the correct times w/rt robot operations, without having to finish all previous TCode first.

We also want to get data back to the client Python script, so that it can store the data for biologists to understand, and/or branch on it later.

We implement this by having a few TCode commands that send SiLA messages, and then sending response data over event streams.

SiLA passthrough is designed to be fairly easy to use, and close to complete. Clients always have the option of talking directly to the SiLA device, though it does probably mean stopping the fleet briefly, or doing some fiddly timing stuff if it becomes possible to pause a single robot.

Every command and event has the SiLA server address, port, and feature name in it.

No locking for now, but we can add it later.

SiLA TCode commands go in module queues. This might mean some REGISTER_MODULEs with null or dummy geometric locations; if this isn't supported, we can add support.

Mock mode:
* By default, every SiLA command gets a response with no data, and a `mock=True` flag. The script can do with that what it wants.
* User can write a dummy SiLA server if they want to, and requests will automatically get sent to it when in mock mode. (Lower priority.)

Datatypes:
* SiLA datatypes are represented as Pydantic JsonValue, except in cases where we know the datatype at writing-schema-time, which is almost none.
* Represent stuff in JSON; see _BaseSilaMessage. Whenever you're sending a SiLA datatype, have an optional `data_type` field, so the sender can specify if it's ambiguous (e.g. float("nan") vs. "nan", or Any).
* If the SiLA response is too large for socket.io, send a response with ok=False, and an EVT_SILA_ERROR. (If a client->server message is too large, the client's socket.io instance will fail, so it's up to it to catch that.)

Observable commands:
* Each should get its own stream. Current code has one subscription per [client, event message type], so unless we want dynamically-generated event message types (we don't), we'll need to change that. The good news is that SiLA basically has its own stream-management stuff, so we can mostly just reuse that.
    * When an observable SiLA TCode command runs, EVT_SILA_RESPONSE will give you the UUID.
    * You can choose to subscribe to the _Info stream, and then you'll get updates as EVT_SILA_INFO. Same for _Intermediate.
    * You can get Result by requesting it.
* The Python client API will simplify stuff a bit. E.g. if you run an observable command, it'll automatically subscribe you, and request the Result once it's finished.

TCode command schemas:
* SILA_COMMAND
    * Along with EVT_TCODE_EXECUTED, this causes a response in the EVT_SILA_RESPONSE channel, containing the SiLA response, including lifetime etc. If the command is observable, you get a UUID that you can then use to subscribe.
    * If the command is observable, it's finished as soon as the server gets the response with the UUID. If it's unobservable, it's finished once the server gets the response. E.g. if you send an unobservable "open door", then commands that `depends_on` it will hopefully be delayed until the door is open.
    * Boolean flag for whether a SiLA error should cause the TCode command to fail and the fleet to pause.
* SILA_PROPERTY
    * For unobservable only. Use REQ_SILA_SUBSCRIBE for observable.
* SILA_WAIT
    * Does nothing.
    * Stalls until the corresponding observable command is finished.
    * Param is the ID of the corresponding SILA_COMMAND TCode, since that's known at tcode-write-time, not the SiLA UUID.
    * Alternately, we could add a WAIT_FOR_SIGNAL tcode command that pauses until an rt-api REQ_FINISH_WAIT, in which case the client can have a thread waiting for the SiLA response and sending the request accordingly. More complex ofc, more round-trips, but also more general. I think we might want that later for e.g. using a barometric pipette to judge fluid volume.

Schemas:
* EVT_SILA_RESPONSE
    * Subscribe with REQ_SUBSCRIBE as usual.
    * One per SILA_COMMAND or SILA_PROPERTY, including failures.
    * Everything that comes back from the SiLA server after you SILA_COMMAND or SILA_PROPERTY.
    * Messages are tagged with TCode command ID's.
    * Comes back at approximately the same time as the corresponding EVT_TCODE_EXECUTED. No ordering guaranteed there.
* EVT_SILA_PROPERTY
* REQ_SILA_SUBSCRIBE(UUID or property name)
* EVT_SILA_INFO, EVT_SILA_INTERMEDIATE
    * Alongside the payload etc., this might contain an updated lifetime.
    * Both send a "finished" message when they're finished.
    * As with other EVT_ streams, these are associated with the client ID, not the connection.
* REQ_SILA_CANCEL(UUID)
    * SiLA also has a "cancel everything" command, but we won't support it here.
* REQ_SILA_GET_RESULT(UUID)
* and relevant RESPs, of course.
* EVT_SILA_ERROR.
    * Idk what this should look like on the inside. I think we should define it as we discover which errors actually happen.
    * Some errors will come in an EVT_SILA_RESPONSE, e.g. an unobservable command that immediately fails.
    * Some errors will come in their respective RESP. For example, REQ_SILA_GET_RESULT on an unfinished command will return "not ready".
* Absent: REQ_SILA_GET_FEATURE_DEFINITION. If you're doing dynamic feature discovery, you should just do raw SiLA.

