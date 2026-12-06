import 'package:flutter/material.dart';
const voidColor=Color(0xff070b14), surfaceColor=Color(0xff0e1525), cyan=Color(0xff22d3ee), indigo=Color(0xff818cf8), amber=Color(0xfff59e0b);
ThemeData relayTheme()=>ThemeData.dark(useMaterial3:true).copyWith(scaffoldBackgroundColor:voidColor,colorScheme:ColorScheme.fromSeed(seedColor:cyan,brightness:Brightness.dark,surface:surfaceColor),cardTheme:const CardThemeData(color:Color(0xc711192c),margin:EdgeInsets.symmetric(vertical:6)));
