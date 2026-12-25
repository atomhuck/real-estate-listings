package ru.realestate;
import java.util.*;import java.net.*;import jakarta.mail.*;import org.springframework.mail.MailSendException;import org.eclipse.angus.mail.smtp.*;
final class DeliveryPolicy{
 enum Kind{TRANSIENT,PERMANENT,UNKNOWN}
 static Kind classify(Throwable error){var q=new ArrayDeque<Throwable>();q.add(error);var seen=Collections.newSetFromMap(new IdentityHashMap<Throwable,Boolean>());boolean temporary=false,permanent=false;
 while(!q.isEmpty()&&seen.size()<32){var t=q.removeFirst();if(!seen.add(t))continue;if(t.getCause()!=null)q.add(t.getCause());if(t instanceof MessagingException m && m.getNextException()!=null)q.add(m.getNextException());if(t instanceof MailSendException m)for(var e:m.getMessageExceptions())q.add(e);
 int code=t instanceof SMTPSendFailedException a?a.getReturnCode():t instanceof SMTPAddressFailedException a?a.getReturnCode():0;
 if(code>=500&&code<600||t instanceof AuthenticationFailedException)permanent=true;
 else if(code>=400&&code<500||t instanceof ConnectException||t instanceof UnknownHostException||t.getClass().getSimpleName().equals("MailConnectException"))temporary=true;
 else if(t instanceof SendFailedException s&&s.getInvalidAddresses()!=null&&s.getInvalidAddresses().length>0)permanent=true;
 }return permanent?Kind.PERMANENT:temporary?Kind.TRANSIENT:Kind.UNKNOWN;}
 static String next(Kind k,int attempts){return switch(k){case PERMANENT->"FAILED";case TRANSIENT->attempts>=5?"FAILED":"RETRY";case UNKNOWN->"UNCERTAIN";};}
}
