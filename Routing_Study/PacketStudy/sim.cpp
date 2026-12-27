// Store-and-forward discrete-event packet simulator. Time in milliseconds.
#include <algorithm>
#include <cmath>
#include <cassert>
#include <cstdint>
#include <deque>
#include <iostream>
#include <fstream>
#include <iomanip>
#include <queue>
#include <random>
#include <vector>
using namespace std;
using U=uint64_t;
struct Rand {
  U state;
  using result_type=U;
  static constexpr U min(){return 0;}
  static constexpr U max(){return UINT64_MAX;}
  U operator()(){
    U z=(state+=0x9e3779b97f4a7c15ULL);
    z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
    z=(z^(z>>27))*0x94d049bb133111ebULL;
    return z^(z>>31);
  }
  double unif(){return ((operator()()>>12)+.5)/4503599627370496.;}
};
struct Edge {int id,resource;double cap,out,ber,prop;};
struct Event {
  double t;int packet,hop,retry;
  bool operator<(const Event& o) const {
    if(t!=o.t)return t>o.t;
    return packet>o.packet;
  }
};
struct Medium {
  deque<double> end;
  double arrival,mean;
  Rand rng;
  void init(U seed,double load) {
    rng.state=seed;mean=.5/load;arrival=-mean*log(rng.unif());
  }
  void expire(double t){while(!end.empty()&&end.front()<=t)end.pop_front();}
  double reserve(double t,double service,int q){
    // Background frames arrive on an exogenous Poisson clock even when the probe waits.
    while(arrival<=t){
      expire(arrival);
      if(int(end.size())<q)end.push_back((end.empty()?arrival:end.back())+.5);
      arrival-=mean*log(rng.unif());
    }
    expire(t);
    if(int(end.size())>=q)return -1;
    double done=(end.empty()?t:end.back())+service;
    end.push_back(done);return done;
  }
};
const int bits=8000;
int main(){
 ifstream in("events.in");
 ofstream out("sim_counts.csv"),trace("trace.csv");
 out<<setprecision(15)<<"job,seed,tx,rx,window_rx,no_route,queue_drop,retry_drop,attempts,retries,outages,decoded_bits,error_bits,rf_attempts,vlc_attempts,delay_sum_ms,late,arrival_span_ms\n";
 trace<<setprecision(13)<<"job,packet,hop,attempt,link_id,arrival_ms,finish_ms,outcome,bit_errors\n";
 int job,case_id,sc,traffic,n,detail;
 while(in>>job>>case_id>>sc>>traffic>>n>>detail){
   vector<Edge> links(n);
   for(auto &x:links) {
     in>>x.id>>x.resource>>x.cap>>x.out>>x.ber>>x.prop;
     assert(in && x.cap>0 && x.out>=0 && x.out<=1 && x.ber>=0 && x.ber<=1);
   }
   const int Q[]={20,40,50},deadlines[]={10,20,200,100};
   const double loads[]={.1,.35,.6};
   const int sent=traffic==2?750:250;
   for(int rep=0;rep<20;rep++){
     U seed=U(20261227+rep)*0xa0761d6478bd642fULL+U(case_id)*0xe7037ed1a0b428dbULL;
     vector<Medium> channel;
     vector<int> order;
     for(auto &x:links){
       auto it=find(order.begin(),order.end(),x.resource);
       if(it==order.end()){
         order.push_back(x.resource);channel.emplace_back();
         channel.back().init(seed^((x.resource+1)*0xd6e8feb86659fd93ULL),loads[sc]);
       }
     }
     int rx=0,window=0,full=0,dropped=0,attempts=0,retries=0,outages=0,err=0,vlc=0,late=0;
     double delay=0,last=0;
     priority_queue<Event> pq;
     if(n)for(int j=0;j<sent;j++)pq.push({j*1000./sent,j,0,0});
     while(!pq.empty()){
       auto ev=pq.top();pq.pop();
       const Edge &x=links[ev.hop];
       auto &q=channel[find(order.begin(),order.end(),x.resource)-order.begin()];
       double end=q.reserve(ev.t,bits/(1000*x.cap)+.05,Q[sc]);
       int errors=0;const char *label=nullptr;
       if(end<0){full++;label="queue";}
       else {
         attempts++;retries+=(ev.retry>0);vlc+=(x.id%2);
         Rand rng{seed^(U(x.id+1)*0x8ebc6af09c88c6e3ULL)^(U(ev.packet+1)*0x589965cc75374cc3ULL)^(U(ev.retry+1)*0x1d8e4e27c47d124fULL)};
         bool outage=rng.unif()<x.out;
         if(outage)outages++;
         else if(x.ber>=1)errors=bits;
         else if(x.ber>0)errors=binomial_distribution<int>(bits,x.ber)(rng);
         err+=errors;
         end+=x.prop;
         if(outage||errors){
           label=outage?"outage":"corrupt";
           if(ev.retry<2)pq.push({end+.1,ev.packet,ev.hop,ev.retry+1});
           else dropped++;
         }else if(ev.hop+1<n){
           label="forward";pq.push({end+.02,ev.packet,ev.hop+1,0});
         }else{
           label="received";rx++;window+=end<=1000.;double dt=end-ev.packet*1000./sent;
           delay+=dt;late+=dt>deadlines[traffic];last=max(last,end);
         }
       }
       if(detail && rep==0)trace<<job<<','<<ev.packet<<','<<ev.hop<<','<<ev.retry+1<<','<<x.id<<','<<ev.t<<','<<end<<','<<label<<','<<errors<<'\n';
     }
     assert(rx+full+dropped+(n?0:sent)==sent);
     out<<job<<','<<20261227+rep<<','<<sent<<','<<rx<<','<<window<<','<<(n?0:sent)<<','<<full<<','<<dropped<<','<<attempts<<','<<retries<<','<<outages<<','<<1LL*(attempts-outages)*bits<<','<<err<<','<<attempts-vlc<<','<<vlc<<','<<delay<<','<<late<<','<<last<<'\n';
   }
 }
 return !out.good();
}
