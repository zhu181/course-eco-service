%% actageo.cls — LaTeX template derived from the 地理学报 (Acta Geographica Sinica)
%% Word submission template supplied by the user (20190408223048.docx).
%%
%% Usage:
%%   \documentclass[UTF8]{actageo}
%%   \begin{document}
%%   \ctitle[Optional subtitle]{Chinese title}
%%   \cauthor{Chinese authors}
%%   \caffiliation{Chinese affiliations}
%%   \begin{cabstract}...\end{cabstract}
%%   \ckeywords{kw1；kw2}
%%   \section{引言} ...
%%   \begin{references}\item ...\end{references}
%%   \etitle{English title}
%%   \eauthor{English authors}
%%   \eaffiliation{English affiliations}
%%   \begin{eabstract}...\end{eabstract}
%%   \ekeywords{kw1; kw2}
%%   \end{document}
%%
%% Compile with XeLaTeX. Fonts are resolved by ctex (SimSun/SimHei/FangSong on
%% Windows, with Noto CJK fallbacks on other systems).

\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{actageo}[2026/12/06 v1.0 Acta Geographica Sinica style]

\DeclareOption*{\PassOptionsToClass{\CurrentOption}{ctexart}}
\ProcessOptions\relax
\LoadClass[UTF8,zihao=5,oneside]{ctexart}
%% ctex's windows fontset maps bold Chinese to SimHei, but a bold request
%% on the SimSun family itself (table headers etc.) still hits an undefined
%% shape; enable fake bold so \textbf renders visibly.
\IfFontExistsTF{SimSun}{%
  \setCJKmainfont[AutoFakeBold=2.5]{SimSun}%
  \setCJKfamilyfont{zhsong}[AutoFakeBold=2.5]{SimSun}}{}
\IfFontExistsTF{FangSong}{%
  \setCJKfamilyfont{zhfang}[AutoFakeBold=2.5]{FangSong}}{}

\RequirePackage{geometry}
\RequirePackage{graphicx}
\RequirePackage{amsmath,amssymb}
\RequirePackage{booktabs}
\RequirePackage{array}
\RequirePackage{caption}
\RequirePackage{enumitem}
\RequirePackage{etoolbox}
\RequirePackage{float}
\RequirePackage{fancyhdr}
%% xurl extends url with breaks at any character (long URLs/paths);
%% load before hyperref so hyperref picks it up.
\RequirePackage{xurl}
\urlstyle{tt}
\RequirePackage{hyperref}

%% Latin/mono fonts that cover Greek and comparison symbols used in prose.
\IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{%
  \IfFontExistsTF{DejaVu Serif}{\setmainfont{DejaVu Serif}}{}}
\IfFontExistsTF{Consolas}{\setmonofont{Consolas}}{%
  \IfFontExistsTF{DejaVu Sans Mono}{\setmonofont{DejaVu Sans Mono}}{}}

%% ------------------------------------------------------------------ page
%% Template page: 184 mm x 260 mm, 20 mm side margins.
\geometry{paperwidth=184mm,paperheight=260mm,
          left=20mm,right=20mm,top=18mm,bottom=20mm,
          headheight=28pt,headsep=4pt,footskip=10mm}
\hypersetup{colorlinks=true,linkcolor=black,citecolor=black,urlcolor=black,
            breaklinks=true,pdftitle={Acta Geographica Sinica manuscript}}

%% ------------------------------------------------------------------ body
%% ---------------------------------------------------------------- header
%% The Word template carries a journal masthead. Setters may be called after
%% \begin{document} once the volume/issue/date are known.
\makeatletter
\def\@agvol{第 xx 卷 第 x 期}
\def\@agdate{20xx 年 x 月}
\def\@agenvol{Vol. xx, No. x}
\def\@agendate{Month, 20xx}
\newcommand{\setagvol}[1]{\def\@agvol{#1}}
\newcommand{\setagdate}[1]{\def\@agdate{#1}}
\newcommand{\setagenvol}[1]{\def\@agenvol{#1}}
\newcommand{\setagendate}[1]{\def\@agendate{#1}}
\fancypagestyle{actageo}{%
  \fancyhf{}%
  \fancyhead[L]{\songti\fontsize{7.5}{9}\selectfont \@agvol\\\@agdate}%
  \fancyhead[C]{\heiti\fontsize{10.5}{12}\selectfont 地\,理\,学\,报\\
                \fontsize{8}{10}\selectfont ACTA GEOGRAPHICA SINICA}%
  \fancyhead[R]{\fontsize{7.5}{9}\selectfont \@agenvol\\\@agendate}%
  \renewcommand{\headrulewidth}{0.4pt}%
  \fancyfoot[C]{\thepage}}
\makeatother
\AtBeginDocument{\pagestyle{actageo}}

\setlength{\parindent}{2em}
\setlength{\parskip}{0pt}
\linespread{1.15}
\renewcommand{\arraystretch}{1.1}
\allowdisplaybreaks

%% ------------------------------------------------------------ headings
\ctexset{
  section={
    format={\songti\fontsize{14}{16}\selectfont},
    name={}, number={\arabic{section}}, aftername={\hspace{0.6em}},
    beforeskip={12pt}, afterskip={8pt}, indent={0pt}
  },
  subsection={
    format={\heiti\fontsize{10.5}{13}\selectfont},
    name={}, number={}, aftername={},
    beforeskip={8pt}, afterskip={4pt}, indent={0pt}
  },
  subsubsection={
    format={\heiti\fontsize{10.5}{13}\selectfont},
    name={}, number={}, aftername={},
    beforeskip={6pt}, afterskip={2pt}, indent={0pt}
  }
}
%% Subsections/subsubsections in this manuscript already carry their numbers
%% in the source heading; suppress LaTeX's automatic numbering below level 1.
\renewcommand{\thesubsection}{}
\renewcommand{\thesubsubsection}{}
\setlist[enumerate]{label=(\arabic*),leftmargin=2em,itemsep=2pt,parsep=0pt}

%% ------------------------------------------------------- Chinese front
\newcommand{\agtitlefont}{\heiti\fontsize{18}{22}\selectfont}
\newcommand{\agsubtitlefont}{\heiti\fontsize{16}{20}\selectfont}
\newcommand{\agauthorfont}{\fangsong\fontsize{14}{18}\selectfont}
\newcommand{\agafffont}{\songti\fontsize{7.5}{10}\selectfont}
\newcommand{\agabsfont}{\songti\fontsize{9}{13}\selectfont}

\newcommand{\ctitle}[2][]{%
  \vspace{14pt}\begin{center}\agtitlefont #2\par
  \ifstrempty{#1}{}{\vspace{2pt}\agsubtitlefont #1\par}\end{center}
  \vspace{6pt}}
\newcommand{\cauthor}[1]{\begin{center}\agauthorfont #1\par\end{center}\vspace{3pt}}
\newcommand{\caffiliation}[1]{\begin{center}\agafffont #1\par\end{center}\vspace{8pt}}

\newenvironment{cabstract}{%
  \par\noindent\agabsfont{\heiti 摘要: }\ignorespaces}{%
  \par\vspace{3pt}}
\newcommand{\ckeywords}[1]{%
  \par\noindent\agabsfont{\heiti 关键词: } #1\par\vspace{8pt}}

%% ------------------------------------------------------- English front
\newcommand{\etitle}[1]{\vspace{26pt}\par
  \begin{center}\fontsize{14}{17}\selectfont\textbf{#1}\par\end{center}\vspace{6pt}}
\newcommand{\eauthor}[1]{\begin{center}\fontsize{10.5}{13}\selectfont #1\par\end{center}\vspace{3pt}}
\newcommand{\eaffiliation}[1]{\begin{center}\fontsize{8}{10}\selectfont #1\par\end{center}\vspace{9pt}}
\newenvironment{eabstract}{%
  \par\noindent\fontsize{10.5}{14}\selectfont\textbf{Abstract: }\ignorespaces}{%
  \par\vspace{3pt}}
\newcommand{\ekeywords}[1]{%
  \par\noindent\fontsize{10.5}{14}\selectfont\textbf{Key words: } #1\par}

%% ---------------------------------------------------------- captions
\DeclareCaptionFont{agcap}{\heiti\fontsize{9}{12}\selectfont}
\captionsetup{font={agcap},labelsep=quad,justification=centering,skip=4pt}
\renewcommand{\figurename}{图}
\renewcommand{\tablename}{表}
%% English caption line placed immediately after \caption by the generator.
\newcommand{\engcap}[1]{%
  \par\vspace{-1pt}{\centering\fontsize{8}{10}\selectfont #1}\par}

%% ------------------------------------------------------------ tables
%% Six-point Song for table bodies, as in the Word template.
\AtBeginEnvironment{tabular}{\songti\fontsize{7.5}{9.5}\selectfont}
\AtBeginEnvironment{tabular*}{\songti\fontsize{7.5}{9.5}\selectfont}
%% Keep long \texttt{...} paths and verbatim commands inside the text block.
\emergencystretch=3em
\usepackage{fvextra}
\RecustomVerbatimEnvironment{verbatim}{Verbatim}{%
  breaklines,breakanywhere,fontsize=\fontsize{7.5}{9.5}\selectfont}
%% Long file paths in \texttt cannot break; route them through \url's
%% break logic (same tt font, but breakable anywhere via xurl).
\let\agtextttplain\texttt
\renewcommand{\texttt}[1]{\url{#1}}
%% Shrink-to-fit WITHOUT ever enlarging: a narrow table keeps its natural
%% 7.5pt size, only a table wider than the text block gets scaled down.
%% (\resizebox{\textwidth}{!} would also blow narrow tables up, which is
%% how oversized table fonts appeared.)
\newsavebox{\agtabbox}
\newenvironment{agfittable}
  {\begin{lrbox}{\agtabbox}\ignorespaces}
  {\end{lrbox}%
   \ifdim\wd\agtabbox>\textwidth
     \resizebox{\textwidth}{!}{\usebox{\agtabbox}}%
   \else
     \usebox{\agtabbox}%
   \fi}

%% ------------------------------------------------------- references
%% Word template: heading 五号黑体; entries 六号宋体, hanging indent 2 chars.
\newlist{agreferences}{enumerate}{1}
\setlist[agreferences]{label={[\arabic*]},leftmargin=2.2em,itemindent=-2.2em,
  itemsep=2pt,parsep=0pt,partopsep=0pt,topsep=4pt}
\newenvironment{references}{%
  \par\heiti\fontsize{10.5}{13}\selectfont 参考文献(References)\par\vspace{2pt}
  \songti\fontsize{7.5}{11}\selectfont
  \begin{agreferences}}{\end{agreferences}\par}

%% ------------------------------------------------------------ quotes
\renewenvironment{quote}{%
  \list{}{\rightmargin=2em\leftmargin=2em}\item\relax\small}{%
  \endlist}

\endinput
