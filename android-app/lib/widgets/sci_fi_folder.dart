import 'package:flutter/material.dart';

class SciFiFolderCard extends StatelessWidget {
  final String title; final int count; final Color accentColor; final bool hasUnread, expanded; final VoidCallback onToggle; final Widget? child;
  const SciFiFolderCard({super.key, required this.title, required this.count, required this.accentColor, required this.hasUnread, required this.expanded, required this.onToggle, this.child});
  @override Widget build(BuildContext context) => Padding(padding: const EdgeInsets.only(top:12, bottom:16), child: Stack(clipBehavior: Clip.none, children:[
    Positioned(top:-12,left:0,child:Container(width:92,height:12,decoration:BoxDecoration(color:accentColor,borderRadius:const BorderRadius.vertical(top:Radius.elliptical(12,10)),boxShadow:[BoxShadow(color:accentColor.withValues(alpha:.3),blurRadius:12)]))),
    _PulseGlow(enabled:hasUnread,accent:accentColor,child:Container(decoration:BoxDecoration(gradient:const LinearGradient(colors:[Color(0xff142038),Color(0xff0b1120)],begin:Alignment.topLeft,end:Alignment.bottomRight),borderRadius:const BorderRadius.only(topRight:Radius.circular(16),bottomLeft:Radius.circular(16),bottomRight:Radius.circular(16)),border:Border.all(color:accentColor.withValues(alpha:hasUnread ? .9 : .34)),boxShadow:[BoxShadow(color:accentColor.withValues(alpha:hasUnread ? .28 : .05),blurRadius:hasUnread?18:4)]),child:Column(children:[
      InkWell(onTap:onToggle,child:Padding(padding:const EdgeInsets.symmetric(horizontal:16,vertical:15),child:Row(children:[Icon(Icons.folder,color:accentColor,size:24),const SizedBox(width:11),Expanded(child:Text(title,style:const TextStyle(fontSize:16,fontWeight:FontWeight.w600),overflow:TextOverflow.ellipsis)),Container(padding:const EdgeInsets.symmetric(horizontal:8,vertical:4),decoration:BoxDecoration(color:accentColor.withValues(alpha:.2),borderRadius:BorderRadius.circular(99)),child:Text('$count',style:const TextStyle(fontSize:12,fontWeight:FontWeight.w600)))]))),
      AnimatedSize(duration:const Duration(milliseconds:200),alignment:Alignment.topCenter,child:expanded?(child??const SizedBox.shrink()):const SizedBox.shrink())
    ])))]));
}
class CompactChatRowData {
  final String id,title,source; final bool active; final VoidCallback? onLongPress;
  const CompactChatRowData({required this.id,required this.title,required this.source,this.active=false,this.onLongPress});
}
class TreeSubgroupSection extends StatelessWidget {
  final String groupTitle; final Color accentColor; final List<CompactChatRowData> rows; final ValueChanged<String> onSelectSession;
  const TreeSubgroupSection({super.key,required this.groupTitle,required this.accentColor,required this.rows,required this.onSelectSession});
  @override Widget build(BuildContext context)=>Container(margin:const EdgeInsets.only(left:20,right:14,top:6,bottom:8),padding:const EdgeInsets.only(left:18),decoration:BoxDecoration(border:Border(left:BorderSide(color:accentColor.withValues(alpha:.65),width:1.5))),child:Column(crossAxisAlignment:CrossAxisAlignment.stretch,children:[Padding(padding:const EdgeInsets.symmetric(horizontal:8,vertical:5),child:Text(groupTitle,style:const TextStyle(fontSize:13.5,fontWeight:FontWeight.w600,color:Color(0xffcbd5e1)))),for(final row in rows)InkWell(onTap:()=>onSelectSession(row.id),onLongPress:row.onLongPress,child:Container(constraints:const BoxConstraints(minHeight:38),margin:const EdgeInsets.only(left:8,top:4),padding:const EdgeInsets.symmetric(horizontal:10,vertical:6),decoration:BoxDecoration(color:row.active?accentColor.withValues(alpha:.14):const Color(0x590f172a),borderRadius:BorderRadius.circular(10)),child:Row(children:[Text('#',style:TextStyle(color:accentColor,fontSize:12)),const SizedBox(width:6),Expanded(child:Text(row.title,overflow:TextOverflow.ellipsis,style:const TextStyle(fontSize:13,fontWeight:FontWeight.w400))),const SizedBox(width:6),Text(row.source,style:const TextStyle(fontSize:11,color:Color(0xff94a3b8)))])))]));
}
enum FilePickerViewMode { largeGrid, smallGrid, masonry, list }


class _PulseGlow extends StatefulWidget {
  final bool enabled; final Color accent; final Widget child;
  const _PulseGlow({required this.enabled,required this.accent,required this.child});
  @override State<_PulseGlow> createState()=>_PulseGlowState();
}
class _PulseGlowState extends State<_PulseGlow> with SingleTickerProviderStateMixin {
  late final AnimationController controller=AnimationController(vsync:this,duration:const Duration(milliseconds:2200));
  @override void initState(){super.initState();if(widget.enabled)controller.repeat(reverse:true);}
  @override void didUpdateWidget(covariant _PulseGlow oldWidget){super.didUpdateWidget(oldWidget);if(widget.enabled&&!oldWidget.enabled)controller.repeat(reverse:true);if(!widget.enabled&&oldWidget.enabled)controller.stop();}
  @override void dispose(){controller.dispose();super.dispose();}
  @override Widget build(BuildContext context)=>AnimatedBuilder(animation:controller,child:widget.child,builder:(context,child)=>Container(decoration:BoxDecoration(borderRadius:BorderRadius.circular(16),boxShadow:widget.enabled?[BoxShadow(color:widget.accent.withValues(alpha:.08+controller.value*.2),blurRadius:6+controller.value*12,spreadRadius:controller.value*2)]:[]),child:child));
}
