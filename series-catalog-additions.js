(async function installSceneSeriesAdditions(){
  // The twenty-two batch addition files are now merged into
  // data/series-catalogue.json by scripts/build-series-catalogue.py, so this script
  // no longer fetches anything. It installs the presentation overrides for series
  // that originally arrived through those batches, then re-renders once.
  try{
    if(typeof seriesCatalog==="undefined" || !Array.isArray(seriesCatalog)) return;

    const installSeriesFranchiseChronology=()=>{
      if(typeof mixedTitle!=="function") return;
      if(mixedTitle.__sceneSeriesFranchiseChronology) return;
      const baseMixedTitle=mixedTitle;
      const wrappedMixedTitle=function(item){
        if(item?.kind==="series"){
          const series=item.item || {};
          const canonical=String(series.title||"").trim();
          const lower=canonical.toLowerCase();
          const year=String(Number(series.yearStart)||0).padStart(4,"0");
          if(lower.startsWith("star trek")) return `star trek ${year}`;
          if(lower.startsWith("stargate")) return `stargate ${year}`;
        }
        return baseMixedTitle(item);
      };
      wrappedMixedTitle.__sceneSeriesFranchiseChronology=true;
      mixedTitle=wrappedMixedTitle;
    };
    installSeriesFranchiseChronology();

    const installStarTrekSeriesCardTitles=()=>{
      if(typeof renderSeriesCard!=="function"){
        setTimeout(installStarTrekSeriesCardTitles,25);
        return;
      }
      if(renderSeriesCard.__sceneStarTrekTwoLine) return;
      if(!document.getElementById("starTrekSeriesCardTitleStyles")){
        const style=document.createElement("style");
        style.id="starTrekSeriesCardTitleStyles";
        style.textContent=`
          .seriesCard .starTrekSeriesSubtitle{
            color:#c59b45!important;
          }
        `;
        document.head.appendChild(style);
      }
      const baseRenderSeriesCard=renderSeriesCard;
      const wrappedRenderSeriesCard=function(series){
        let html=baseRenderSeriesCard(series);
        if(series?.id==="xena-warrior-princess-1995"){
          const displayed=series.cardTitle || series.title;
          const original=`<div class="cardTitle">${escapeHtml(displayed)}</div>`;
          const replacement=`<div class="cardTitle">Xena</div><div class="cardSubtitle starTrekSeriesSubtitle">Warrior Princess</div>`;
          return html.replace(original,replacement);
        }
        const starTrekSubtitles={
          "star-trek-deep-space-nine-1993":"Deep Space Nine",
          "star-trek-enterprise-2001":"Enterprise",
          "star-trek-voyager-1995":"Voyager",
          "star-trek-the-next-generation-1987":"The Next Generation",
          "star-trek-strange-new-worlds-2019":"Strange New Worlds"
        };
        const subtitle=starTrekSubtitles[series?.id] || "";
        if(!subtitle) return html;
        const displayed=series.cardTitle || series.title;
        const original=`<div class="cardTitle">${escapeHtml(displayed)}</div>`;
        const replacement=`<div class="cardTitle">Star Trek</div><div class="cardSubtitle starTrekSeriesSubtitle">${escapeHtml(subtitle)}</div>`;
        return html.replace(original,replacement);
      };
      wrappedRenderSeriesCard.__sceneStarTrekTwoLine=true;
      renderSeriesCard=wrappedRenderSeriesCard;
    };
    installStarTrekSeriesCardTitles();

    if(typeof renderLibrary==="function") renderLibrary();
  }catch(error){
    console.error(error);
  }
})();
