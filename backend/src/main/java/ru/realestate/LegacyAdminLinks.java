package ru.realestate;
import org.springframework.stereotype.Controller;import org.springframework.web.bind.annotation.*;
@Controller class LegacyAdminLinks{
 @GetMapping("/admin/newbuildings/building/") String buildings(){return "redirect:/admin/catalog/";}
 @GetMapping("/admin/newbuildings/building/add/") String add(){return "redirect:/admin/catalog/0/";}
 @GetMapping("/admin/newbuildings/building/{id:[0-9]+}/change/") String change(@PathVariable long id){return "redirect:/admin/catalog/"+id+"/";}
 @GetMapping("/admin/newbuildings/person/") String leads(){return "redirect:/admin/leads/";}
 @GetMapping({"/admin/auth/user/","/admin/auth/group/"}) String users(){return "redirect:/admin/staff/";}
 @GetMapping("/admin/newbuildings/person/add/") String addLead(){return "redirect:/admin/leads/add/";}
 @GetMapping("/admin/newbuildings/person/{id:[0-9]+}/change/") String changeLead(@PathVariable long id){return "redirect:/admin/leads/"+id+"/";}
 @GetMapping("/admin/newbuildings/person/{id:[0-9]+}/history/") String historyLead(@PathVariable long id){return "redirect:/admin/leads/"+id+"/history/";}
 @GetMapping("/admin/newbuildings/building/{id:[0-9]+}/history/") String historyBuilding(@PathVariable long id){return "redirect:/admin/catalog/"+id+"/history/";}
 @GetMapping("/admin/auth/user/add/") String addUser(){return "redirect:/admin/staff/user/0/";}
 @GetMapping("/admin/auth/group/add/") String addGroup(){return "redirect:/admin/staff/group/0/";}
 @GetMapping("/admin/auth/user/{id:[0-9]+}/change/") String changeUser(@PathVariable long id){return "redirect:/admin/staff/user/"+id+"/";}
 @GetMapping("/admin/auth/group/{id:[0-9]+}/change/") String changeGroup(@PathVariable long id){return "redirect:/admin/staff/group/"+id+"/";}
}
