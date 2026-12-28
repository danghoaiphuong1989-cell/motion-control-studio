/* Parse account identifiers locally. Never send extra fields to the server. */
(function (root) {
  'use strict';
  const emailPattern = /^[^\s@|;,="<>]+@[^\s@|;,="<>]+\.[^\s@|;,="<>]+$/;
  function extract(value, emailOnly=false) {
    let line=String(value??'').replace(/^\uFEFF/,'').trim();
    if(!line) return null;
    line=line.replace(/^"/,'').trim();
    const packed=line.includes('|');
    let name=line.split('|',1)[0].trim().replace(/^"|"$/g,'').trim();
    if(!name || name.length>200 || /[\x00-\x1f;=]/.test(name)) return null;
    if((packed||emailOnly)&&!emailPattern.test(name)) return null;
    return {name,discarded:packed};
  }
  function csvRows(text) {
    let rows=[],row=[],field='',quoted=false;
    text=String(text).replace(/^\uFEFF/,'');
    for(let i=0;i<text.length;i++){
      const c=text[i];
      if(quoted){
        if(c==='"'&&text[i+1]==='"'){field+='"';i++}
        else if(c==='"')quoted=false;
        else field+=c;
      }else if(c==='"'&&!field){quoted=true}
      else if(c===','){row.push(field);field=''}
      else if(c==='\n'||c==='\r'){
        if(c==='\r'&&text[i+1]==='\n')i++;
        row.push(field);rows.push(row);row=[];field='';
      }else field+=c;
    }
    if(field||row.length){row.push(field);rows.push(row)}
    return rows;
  }
  function parse(text,csv=false){
    const rows=csv?csvRows(text):String(text).split(/\r?\n/).map(line=>[line]);
    const identifiers=[];let invalid=0,discarded=0,duplicates=0;
    const seen=new Set(), packedBatch=rows.some(r=>String(r[0]??'').includes('|'));
    if(csv&&rows.length&&/^(email|name|account|tài khoản)$/i.test(rows[0][0].replace(/^\uFEFF/,'').trim()))rows.shift();
    for(const row of rows){
      if(!String(row[0]??'').trim().replace(/^"$/,''))continue;
      const entry=extract(row[0],packedBatch);
      if(!entry){invalid++;continue}
      if(entry.discarded||row.length>1)discarded++;
      const key=entry.name.toLowerCase();
      if(seen.has(key)){duplicates++;continue}
      seen.add(key);identifiers.push(entry.name);
    }
    if(identifiers.length>500)throw Error('Tối đa 500 tài khoản mỗi lần.');
    return {identifiers,invalid,discarded,duplicates};
  }
  const api={extract,parse};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.MuseAccountImport=api;
})(typeof window!=='undefined'?window:globalThis);
