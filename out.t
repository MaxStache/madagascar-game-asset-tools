======== Loading Locals ========

0 play music::behavior
	-> Its a behavior
	-> DeclType: behavior, TypeIdx: 5

1 stop the old music after we fade it out::behavior
	-> Its a behavior
	-> DeclType: behavior, TypeIdx: 5

2 play the new music and fade it in::behavior
	-> Its a behavior
	-> DeclType: behavior, TypeIdx: 5

3 don't play music::behavior
	-> Its a behavior
	-> DeclType: behavior, TypeIdx: 5

4 current music::user::sound
	-> TYPE NOT IN REGISTRY: sound, using default (ValueInterface)
	-> Its a user reference, valueType: IntMeasurement
	-> ValueType: IntMeasurement
	-> DeclType: sound, TypeIdx: 6

5 debounce::user::value
	-> Its a user reference, valueType: IntMeasurement
	-> ValueType: IntMeasurement
	-> DeclType: value, TypeIdx: 0

6 music volume override::user::value
	-> Its a user reference, valueType: IntMeasurement
	-> ValueType: IntMeasurement
	-> DeclType: value, TypeIdx: 0

7 timer::user::value
	-> Its a user reference, valueType: IntMeasurement
	-> ValueType: IntMeasurement
	-> DeclType: value, TypeIdx: 0
SymbolScope(table=[NameEntry(name='Level_Music::user::sound', value=0, nameHash=3184392210, refCount=0), NameEntry(name='Cut-scene Active::value', value=0, nameHash=3096867926, refCount=0), NameEntry(name='Time_ran_out::message', value=0, nameHash=3826894661, refCount=0), NameEntry(name='players::set::actor', value=0, nameHash=289229928, refCount=0), NameEntry(name='Script Time::value', value=0, nameHash=1533376594, refCount=0)])
SymbolScope(table=[NameEntry(name='play music::behavior', value=0, nameHash=2671870266, refCount=0), NameEntry(name='stop the old music after we fade it out::behavior', value=0, nameHash=3417627253, refCount=0), NameEntry(name='play the new music and fade it in::behavior', value=0, nameHash=2286178519, refCount=0), NameEntry(name="don't play music::behavior", value=0, nameHash=1502801017, refCount=0), NameEntry(name='current music::user::sound', value=0, nameHash=3878008606, refCount=0), NameEntry(name='debounce::user::value', value=0, nameHash=3436750754, refCount=0), NameEntry(name='music volume override::user::value', value=0, nameHash=275041456, refCount=0), NameEntry(name='timer::user::value', value=0, nameHash=3654374863, refCount=0), NameEntry(name='my::actor', value=0, nameHash=744519722, refCount=0)])

============= Instructions =============
INSTR COUNT: 76

0 255 <CONTROL>
	-> Cloned, Op Class Name: OpPreScript

1 255 <CONTROL>
	-> Cloned, Op Class Name: OpStartup

2 0 comment:::op-code
!!!!! CLONED OPCOMMENT
	-> TO USE THIS SCRIPT,
	-> Cloned, Op Class Name: OpComment

3 0 comment:::op-code
!!!!! CLONED OPCOMMENT
	-> 1. SET THE "LEVEL MUSIC" Global to the music you want. This will change the music with a .6 second fade on old music
	-> Cloned, Op Class Name: OpComment

4 0 comment:::op-code
!!!!! CLONED OPCOMMENT
	-> 2. Music activated inside a cutscene is 100% volume.
	-> Cloned, Op Class Name: OpComment

5 0 comment:::op-code
!!!!! CLONED OPCOMMENT
	-> 3. If music is running when a cutscene starts it will cut volume to 30%
	-> Cloned, Op Class Name: OpComment

6 0 comment:::op-code
!!!!! CLONED OPCOMMENT
	-> 4. When changing music inside a cutscene, leave a 1 frame saftey margin after you start cutscene
	-> Cloned, Op Class Name: OpComment

7 1 create variable::op-code
!!!!! CLONED VAR CREATE
	-> Cloned, Op Class Name: VariableCreate

8 2 set reference::op-code
	-> UNREGISTERED OPCODE TYPE set reference::op-code
	-> Cloned, Op Class Name: ValueCheck

9 1 create variable::op-code
!!!!! CLONED VAR CREATE
	-> Cloned, Op Class Name: VariableCreate

10 1 create variable::op-code
!!!!! CLONED VAR CREATE
	-> Cloned, Op Class Name: VariableCreate

11 1 create variable::op-code
!!!!! CLONED VAR CREATE
	-> Cloned, Op Class Name: VariableCreate

12 3 play sound::op-code
	-> UNREGISTERED OPCODE TYPE play sound::op-code
	-> Cloned, Op Class Name: ValueCheck

13 255 <CONTROL>
	-> Cloned, Op Class Name: OpShutDown

14 4 print::op-code
	-> UNREGISTERED OPCODE TYPE print::op-code
<tfbscript2.userreference.UserReference object at 0x1012fb9d0>
<tfbscript2.intmeasurement.IntMeasurement object at 0x1012aaba0>
47983790
1
